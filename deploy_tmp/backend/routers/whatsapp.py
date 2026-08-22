"""
Odyssey WhatsApp Bot - Stateful Conversational Triage Assistant
Handles: OTP Login → Menu → Multi-Document Upload → Comprehensive Analysis
"""
from fastapi import APIRouter, Request
from fastapi.responses import Response
from twilio.twiml.messaging_response import MessagingResponse
import httpx
import tempfile
import os
import random
import time

router = APIRouter()

# ============================================================
# IN-MEMORY SESSION STORE
# Key: phone number (e.g. "whatsapp:+919876543210")
# ============================================================
sessions = {}

# Session states
STATE_NEW = "new"
STATE_AWAITING_OTP = "awaiting_otp"
STATE_MAIN_MENU = "main_menu"
STATE_UPLOADING = "uploading_docs"
STATE_ANALYZING = "analyzing"


def get_session(phone: str) -> dict:
    """Get or create a session for a phone number."""
    if phone not in sessions:
        sessions[phone] = {
            "state": STATE_NEW,
            "otp": None,
            "otp_timestamp": 0,
            "verified": False,
            "name": None,
            "phone": phone,
            "uploaded_files": [],      # list of temp file paths
            "uploaded_names": [],      # original file names
        }
    return sessions[phone]


def generate_otp() -> str:
    """Generate a 4-digit OTP."""
    return str(random.randint(1000, 9999))


def build_welcome_message() -> str:
    return (
        "*Welcome to Odyssey* - Smart Triage Assistant for Rare Diseases\n\n"
        "Odyssey analyzes your medical documents (blood reports, scans, genetic tests) "
        "and detects patterns of 510+ rare diseases that may have been missed.\n\n"
        "To get started, we need to verify your identity.\n"
        "An OTP has been sent to this number.\n\n"
        "Please reply with the *4-digit OTP* to continue."
    )


def build_menu_message(name: str = "there") -> str:
    return (
        f"Hi *{name}*! You are verified.\n\n"
        "What would you like to do?\n\n"
        "*1.* Health Issue Finder (Upload medical documents for AI analysis)\n"
        "*2.* Quick Symptom Check (Describe your symptoms)\n"
        "*3.* About Odyssey\n\n"
        "Reply with *1*, *2*, or *3*."
    )


def build_upload_prompt(count: int = 0) -> str:
    if count == 0:
        return (
            "You selected *Health Issue Finder*\n\n"
            "Please upload your medical documents one by one.\n"
            "Supported formats: PDF, JPG, PNG\n\n"
            "Examples of documents to upload:\n"
            "- Blood test reports\n"
            "- Urine test reports\n"
            "- Radiology reports (MRI, CT, X-ray)\n"
            "- Genetic test results\n"
            "- Clinical notes from doctors\n"
            "- Pathology reports\n"
            "- Medication lists\n\n"
            "Send your *first document* now."
        )
    else:
        return (
            f"Document #{count} received!\n\n"
            "Do you have more documents to upload?\n\n"
            "*Send the next document* or type *done* to start the analysis."
        )


def format_diagnosis_results(result: dict) -> str:
    """Format the comprehensive diagnosis results for WhatsApp."""
    diagnoses = result.get("diagnosis_results", [])
    
    if not diagnoses:
        return (
            "*Odyssey Analysis Complete*\n\n"
            "No rare disease patterns were detected in your documents.\n\n"
            "This is a preliminary screening only. "
            "If you have concerns, please consult a healthcare professional.\n\n"
            "Type *menu* to go back to the main menu."
        )
    
    # Build response with top 5 results
    msg = "*Odyssey Analysis Complete*\n\n"
    msg += f"Documents analyzed: {result.get('documents_processed', 'N/A')}\n"
    msg += f"Diseases screened: 510\n\n"
    msg += "*Top Findings:*\n"
    msg += "─────────────────\n"
    
    for i, diag in enumerate(diagnoses[:5], 1):
        disease = diag.get("disease", "Unknown")
        score = diag.get("score", 0.0)
        label = diag.get("confidence_label", "")
        
        # Score bar
        filled = int(score * 10)
        bar = "█" * filled + "░" * (10 - filled)
        
        msg += f"\n*{i}. {disease}*\n"
        msg += f"   Score: {score:.2f} [{bar}]\n"
        msg += f"   {label}\n"
    
    # Add top result details
    top = diagnoses[0]
    explanation = top.get("explanation", {})
    evidence = explanation.get("evidence_breakdown", [])
    actions = explanation.get("action_plan", [])
    
    if evidence:
        msg += "\n*Key Evidence Found:*\n"
        for e in evidence[:4]:
            msg += f"  - {e}\n"
    
    if actions:
        msg += "\n*Recommended Next Steps:*\n"
        for a in actions[:3]:
            msg += f"  - {a}\n"
    
    msg += (
        "\n_This is an AI-assisted preliminary screening. "
        "Always consult a qualified healthcare professional for diagnosis._\n\n"
        "Type *menu* to go back to the main menu."
    )
    
    return msg


# ============================================================
# MAIN WEBHOOK
# ============================================================
@router.post("/api/whatsapp")
async def whatsapp_webhook(request: Request):
    """Main webhook handler for Twilio WhatsApp messages."""
    form_data = await request.form()
    
    phone = form_data.get("From", "")           # e.g. "whatsapp:+919876543210"
    body = form_data.get("Body", "").strip()     # text message
    num_media = int(form_data.get("NumMedia", 0))
    profile_name = form_data.get("ProfileName", "")  # WhatsApp display name
    
    session = get_session(phone)
    resp = MessagingResponse()
    
    # ── GLOBAL COMMANDS (work in any state) ──
    if body.lower() in ["restart", "reset", "start over"]:
        session["state"] = STATE_NEW
        session["verified"] = False
        session["uploaded_files"] = []
        session["uploaded_names"] = []
    
    if body.lower() == "menu" and session["verified"]:
        session["state"] = STATE_MAIN_MENU
        session["uploaded_files"] = []
        session["uploaded_names"] = []
        resp.message(build_menu_message(session.get("name", "there")))
        return Response(content=str(resp), media_type="application/xml")
    
    # ── STATE: NEW USER ──
    if session["state"] == STATE_NEW:
        otp = generate_otp()
        session["otp"] = otp
        session["otp_timestamp"] = time.time()
        session["state"] = STATE_AWAITING_OTP
        session["name"] = profile_name or "there"
        
        # In a real app, you'd send OTP via SMS. For demo, we send it in the same chat.
        resp.message(build_welcome_message())
        resp.message(f"Your OTP is: *{otp}*\n\n(In production, this would be sent via SMS)")
        return Response(content=str(resp), media_type="application/xml")
    
    # ── STATE: AWAITING OTP ──
    elif session["state"] == STATE_AWAITING_OTP:
        if body == session["otp"]:
            # OTP verified!
            session["verified"] = True
            session["state"] = STATE_MAIN_MENU
            resp.message(build_menu_message(session.get("name", "there")))
        else:
            # Wrong OTP
            elapsed = time.time() - session["otp_timestamp"]
            if elapsed > 300:  # 5 min expiry
                otp = generate_otp()
                session["otp"] = otp
                session["otp_timestamp"] = time.time()
                resp.message(f"Your previous OTP has expired. New OTP: *{otp}*")
            else:
                resp.message(f"Incorrect OTP. Please try again.\n\nHint: Check the OTP sent above.")
        return Response(content=str(resp), media_type="application/xml")
    
    # ── STATE: MAIN MENU ──
    elif session["state"] == STATE_MAIN_MENU:
        if body == "1":
            session["state"] = STATE_UPLOADING
            session["uploaded_files"] = []
            session["uploaded_names"] = []
            resp.message(build_upload_prompt(0))
        elif body == "2":
            resp.message(
                "*Quick Symptom Check*\n\n"
                "Describe your symptoms in a message. For example:\n"
                "_I have had tremors, jaundice, and fatigue for 2 years_\n\n"
                "Or type *menu* to go back."
            )
        elif body == "3":
            resp.message(
                "*About Odyssey*\n\n"
                "Odyssey is a Smart Triage Assistant for rare diseases.\n\n"
                "- Screens for *510+ rare diseases*\n"
                "- Maps *337 genetic variants*\n"
                "- Analyzes blood reports, scans, genetic tests, clinical notes\n"
                "- Cross-correlates findings across multiple documents\n"
                "- Builds a medical timeline and detects hidden patterns\n\n"
                "Rare disease patients visit 7+ doctors over 5-7 years before "
                "getting diagnosed. Odyssey aims to shorten that diagnostic odyssey.\n\n"
                "Type *menu* to go back."
            )
        else:
            resp.message("Please reply with *1*, *2*, or *3* to choose an option.\n\nOr type *menu* to see the menu again.")
        return Response(content=str(resp), media_type="application/xml")
    
    # ── STATE: UPLOADING DOCUMENTS ──
    elif session["state"] == STATE_UPLOADING:
        
        # User sent a document or photo
        if num_media > 0:
            media_url = form_data.get("MediaUrl0")
            content_type = form_data.get("MediaContentType0", "")
            
            ext = ".pdf" if "pdf" in content_type else ".jpg"
            file_name = f"doc_{len(session['uploaded_files']) + 1}{ext}"
            
            try:
                # Download the media from Twilio
                async with httpx.AsyncClient() as client:
                    media_response = await client.get(media_url)
                
                if media_response.status_code == 200:
                    # Save temporarily
                    fd, temp_path = tempfile.mkstemp(suffix=ext)
                    with os.fdopen(fd, 'wb') as f:
                        f.write(media_response.content)
                    
                    session["uploaded_files"].append(temp_path)
                    session["uploaded_names"].append(file_name)
                    
                    count = len(session["uploaded_files"])
                    resp.message(build_upload_prompt(count))
                else:
                    resp.message("Failed to download the document. Please try sending it again.")
            except Exception as e:
                resp.message(f"Error receiving document: {str(e)}")
        
        # User typed "done" or "no" - run analysis
        elif body.lower() in ["done", "no", "no more", "that's all", "thats all", "nope", "analyze", "finish"]:
            if len(session["uploaded_files"]) == 0:
                resp.message("You haven't uploaded any documents yet. Please send a document first.")
            else:
                count = len(session["uploaded_files"])
                session["state"] = STATE_ANALYZING
                resp.message(
                    f"Analyzing *{count} document(s)* against 510 rare diseases...\n\n"
                    "This may take a moment. Please wait."
                )
                
                # Run the comprehensive analysis
                try:
                    analysis_result = await run_comprehensive_analysis(session)
                    resp.message(format_diagnosis_results(analysis_result))
                except Exception as e:
                    resp.message(f"Analysis error: {str(e)}\n\nType *menu* to try again.")
                
                # Clean up temp files
                for fp in session["uploaded_files"]:
                    if os.path.exists(fp):
                        os.remove(fp)
                session["uploaded_files"] = []
                session["uploaded_names"] = []
                session["state"] = STATE_MAIN_MENU
        
        # User typed "yes" or similar
        elif body.lower() in ["yes", "yeah", "yep", "more", "y"]:
            resp.message("Send the next document.")
        
        else:
            count = len(session["uploaded_files"])
            if count > 0:
                resp.message(
                    f"You have uploaded *{count}* document(s) so far.\n\n"
                    "Send another document, or type *done* to start the analysis."
                )
            else:
                resp.message("Please upload a medical document (photo or PDF).")
        
        return Response(content=str(resp), media_type="application/xml")
    
    # Fallback
    resp.message("Something went wrong. Type *restart* to start over.")
    return Response(content=str(resp), media_type="application/xml")


# ============================================================
# COMPREHENSIVE ANALYSIS (sends all docs to case-file endpoint)
# ============================================================
async def run_comprehensive_analysis(session: dict) -> dict:
    """Send all uploaded documents to the case-file analysis endpoint."""
    
    files = []
    for i, (path, name) in enumerate(zip(session["uploaded_files"], session["uploaded_names"])):
        content_type = "application/pdf" if path.endswith(".pdf") else "image/jpeg"
        files.append(("files", (name, open(path, "rb"), content_type)))
    
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                "http://127.0.0.1:8000/api/analyze/case-file",
                files=files,
                data={"age": 0, "sex": "unknown", "symptoms": ""}
            )
        
        if response.status_code == 200:
            return response.json()
        else:
            # Fallback: if case-file fails, try analyzing the first document individually
            with open(session["uploaded_files"][0], "rb") as f:
                name = session["uploaded_names"][0]
                content_type = "application/pdf" if name.endswith(".pdf") else "image/jpeg"
                files_single = {"file": (name, f, content_type)}
                data = {"age": 0, "sex": "unknown", "symptoms": ""}
                
                async with httpx.AsyncClient(timeout=60.0) as client:
                    resp = await client.post(
                        "http://127.0.0.1:8000/api/analyze/single",
                        files=files_single,
                        data=data
                    )
            return resp.json()
    finally:
        # Close all file handles
        for _, file_tuple in files:
            try:
                file_tuple[1].close()
            except:
                pass
