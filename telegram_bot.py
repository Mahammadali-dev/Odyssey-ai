import os
import httpx
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# --- CONFIGURATION ---
# PUT YOUR BOTFATHER TOKEN HERE
BOT_TOKEN = "YOUR_TELEGRAM_BOT_TOKEN_HERE" 
API_URL = "http://localhost:8000/api/analyze/single"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send a welcome message when the command /start is issued."""
    welcome_text = (
        "Welcome to *Odyssey* - Smart Triage Assistant\n\n"
        "I analyze medical documents to detect rare disease patterns.\n\n"
        "📤 *How to use:*\n"
        "Simply upload a medical document (PDF, JPG, PNG of a blood report, clinical note, etc.) "
        "and I will analyze it instantly."
    )
    await update.message.reply_markdown(welcome_text)

async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle incoming documents or photos."""
    message = update.message
    
    # Check if it's a document or a photo
    if message.document:
        file_obj = await message.document.get_file()
        file_name = message.document.file_name
    elif message.photo:
        file_obj = await message.photo[-1].get_file() # Get highest resolution photo
        file_name = "image_upload.jpg"
    else:
        return

    await message.reply_text(f"⏳ Downloading {file_name} and analyzing... Please wait.")

    # 1. Download file temporarily
    temp_path = f"temp_{file_name}"
    await file_obj.download_to_drive(temp_path)

    try:
        # 2. Send to our FastAPI Backend
        with open(temp_path, "rb") as f:
            files = {"file": (file_name, f, "application/octet-stream")}
            data = {"age": 0, "sex": "unknown", "symptoms": ""} # Default data
            
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(API_URL, files=files, data=data)
        
        if response.status_code != 200:
            await message.reply_text("❌ Error processing document in backend.")
            return

        result = response.json()
        
        # 3. Format the response for Telegram
        diagnoses = result.get("diagnosis_results", [])
        
        if not diagnoses:
            await message.reply_text("✅ Analysis complete. No rare disease patterns detected in this document.")
        else:
            top_result = diagnoses[0]
            disease = top_result.get("disease", "Unknown")
            score = top_result.get("score", 0.0)
            confidence = top_result.get("confidence_label", "")
            
            # Extract action plan and evidence
            explanation = top_result.get("explanation", {})
            action_plan = "\n".join([f"• {a}" for a in explanation.get("action_plan", [])])
            evidence = "\n".join([f"• {e}" for e in explanation.get("evidence_breakdown", [])][:5]) # Show top 5
            
            reply = (
                f"🚨 *Triage Analysis Complete*\n\n"
                f"🧬 *Top Match:* {disease}\n"
                f"📊 *Score:* {score:.2f} ({confidence})\n\n"
                f"🔍 *Key Evidence Found:*\n{evidence}\n\n"
                f"📋 *Recommended Next Steps:*\n{action_plan}"
            )
            await message.reply_markdown(reply)

    except Exception as e:
        await message.reply_text(f"❌ An error occurred: {str(e)}")
    
    finally:
        # Clean up the temporary file
        if os.path.exists(temp_path):
            os.remove(temp_path)

def main() -> None:
    """Start the bot."""
    if BOT_TOKEN == "YOUR_TELEGRAM_BOT_TOKEN_HERE":
        print("ERROR: Please replace BOT_TOKEN with your actual token from @BotFather!")
        return

    # Create the Application
    application = Application.builder().token(BOT_TOKEN).build()

    # Commands
    application.add_handler(CommandHandler("start", start))
    
    # Handle both Documents (PDFs/txt) and Photos (JPG/PNG)
    application.add_handler(MessageHandler(filters.Document.ALL | filters.PHOTO, handle_document))

    # Run the bot
    print("Telegram Bot is running! Waiting for messages...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
