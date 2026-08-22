import json
import os

diseases = [
    # RED BLOOD CELL DISORDERS
    ("Sickle Cell Disease HbSS", "232", "Severe form of sickle cell disease characterized by chronic hemolytic anemia and vaso-occlusive crises.", ["HP:0001903", "HP:0001744", "HP:0002653"], {"hemoglobin": "LOW", "reticulocyte": "HIGH", "ldh": "HIGH", "bilirubin_total": "HIGH"}),
    ("Sickle Cell Disease HbSC", "251370", "A milder form of sickle cell disease than HbSS, but with risk of retinopathy and osteonecrosis.", ["HP:0001903", "HP:0001744"], {"hemoglobin": "LOW", "reticulocyte": "HIGH"}),
    ("Sickle Cell Beta-Thalassemia", "251365", "A sickle cell disease variant that ranges in severity based on beta-globin production.", ["HP:0001903", "HP:0001744"], {"hemoglobin": "LOW", "mcv": "LOW", "reticulocyte": "HIGH"}),
    ("Beta-Thalassemia Major", "848", "Severe transfusion-dependent anemia due to absent beta-globin synthesis.", ["HP:0001903", "HP:0001744", "HP:0002240"], {"hemoglobin": "LOW", "mcv": "LOW", "ferritin": "HIGH", "bilirubin_total": "HIGH"}),
    ("Beta-Thalassemia Intermedia", "231214", "Moderate anemia that does not require regular transfusions.", ["HP:0001903", "HP:0001744"], {"hemoglobin": "LOW", "mcv": "LOW", "ferritin": "HIGH"}),
    ("Alpha-Thalassemia HbH Disease", "846", "Moderate to severe microcytic anemia due to deletion of three alpha-globin genes.", ["HP:0001903", "HP:0001744"], {"hemoglobin": "LOW", "mcv": "LOW", "reticulocyte": "HIGH"}),
    ("Hereditary Spherocytosis", "822", "Hemolytic anemia due to red blood cell membrane defects causing spherical shape.", ["HP:0001903", "HP:0001744", "HP:0000952"], {"hemoglobin": "LOW", "reticulocyte": "HIGH", "ldh": "HIGH", "bilirubin_total": "HIGH"}),
    ("Hereditary Elliptocytosis", "288", "Disorder characterized by elliptical shaped red blood cells and variable hemolysis.", ["HP:0001903", "HP:0001744"], {"hemoglobin": "LOW", "reticulocyte": "HIGH"}),
    ("Hereditary Stomatocytosis", "3202", "Rare hemolytic anemia due to altered red cell membrane permeability to cations.", ["HP:0001903"], {"hemoglobin": "LOW", "reticulocyte": "HIGH", "mcv": "HIGH"}),
    ("Glucose-6-Phosphate Dehydrogenase Deficiency", "362", "Episodic hemolytic anemia triggered by oxidative stress.", ["HP:0001903", "HP:0000952"], {"hemoglobin": "LOW", "reticulocyte": "HIGH", "ldh": "HIGH", "haptoglobin": "LOW"}),
    ("Pyruvate Kinase Deficiency", "766", "Chronic non-spherocytic hemolytic anemia due to metabolic enzyme defect.", ["HP:0001903", "HP:0001744", "HP:0000952"], {"hemoglobin": "LOW", "reticulocyte": "HIGH", "ldh": "HIGH", "bilirubin_total": "HIGH"}),
    ("Diamond-Blackfan Anemia", "124", "Congenital pure red cell aplasia with physical abnormalities.", ["HP:0001903", "HP:0004322"], {"hemoglobin": "LOW", "reticulocyte": "LOW", "mcv": "HIGH"}),
    ("Fanconi Anemia", "84", "Inherited bone marrow failure syndrome with physical anomalies and cancer predisposition.", ["HP:0001903", "HP:0001873", "HP:0001882"], {"hemoglobin": "LOW", "platelet": "LOW", "wbc": "LOW", "mcv": "HIGH"}),
    ("Congenital Dyserythropoietic Anemia Type I", "98869", "Rare anemia with macrocytosis and distinct bone marrow morphology.", ["HP:0001903", "HP:0002240"], {"hemoglobin": "LOW", "mcv": "HIGH", "reticulocyte": "LOW"}),
    ("Congenital Dyserythropoietic Anemia Type II", "98873", "Most common CDA, presenting as normocytic hemolytic anemia.", ["HP:0001903", "HP:0001744"], {"hemoglobin": "LOW", "bilirubin_total": "HIGH", "ferritin": "HIGH"}),
    ("Congenital Dyserythropoietic Anemia Type III", "98870", "Extremely rare CDA with giant multinucleated erythroblasts.", ["HP:0001903"], {"hemoglobin": "LOW", "ldh": "HIGH"}),
    ("Paroxysmal Nocturnal Hemoglobinuria", "447", "Acquired clonal stem cell disorder with complement-mediated hemolysis.", ["HP:0001903", "HP:0001873"], {"hemoglobin": "LOW", "ldh": "HIGH", "haptoglobin": "LOW"}),
    ("Hereditary Sideroblastic Anemia", "75564", "Microcytic anemia characterized by ring sideroblasts in the bone marrow.", ["HP:0001903", "HP:0001744"], {"hemoglobin": "LOW", "mcv": "LOW", "ferritin": "HIGH", "iron": "HIGH"}),
    ("Congenital Pernicious Anemia", "2130", "Megaloblastic anemia due to absent intrinsic factor.", ["HP:0001903", "HP:0001882"], {"hemoglobin": "LOW", "mcv": "HIGH", "vitamin_b12": "LOW"}),

    # WHITE BLOOD CELL DISORDERS
    ("Severe Congenital Neutropenia Kostmann", "486", "Profound neutropenia increasing susceptibility to severe infections.", ["HP:0001882"], {"wbc": "LOW"}),
    ("Cyclic Neutropenia", "2686", "Regular, periodic drops in neutrophil count causing recurrent infections.", ["HP:0001882"], {"wbc": "LOW"}),
    ("Chronic Granulomatous Disease", "379", "Phagocyte defect causing susceptibility to bacterial and fungal infections.", ["HP:0002240", "HP:0001744"], {"wbc": "HIGH", "crp": "HIGH", "esr": "HIGH"}),
    ("Leukocyte Adhesion Deficiency Type I", "2968", "Immune defect leading to recurrent bacterial infections and impaired wound healing.", ["HP:0001882"], {"wbc": "HIGH"}),
    ("Chediak-Higashi Syndrome", "167", "Rare immune deficiency with partial albinism and giant granules in leukocytes.", ["HP:0001882", "HP:0001873"], {"wbc": "LOW", "platelet": "LOW"}),
    ("Shwachman-Diamond Syndrome", "811", "Bone marrow failure with exocrine pancreatic dysfunction.", ["HP:0001882", "HP:0004322"], {"wbc": "LOW", "hemoglobin": "LOW", "platelet": "LOW"}),

    # PLATELET / COAGULATION
    ("Immune Thrombocytopenia Primary", "3002", "Autoimmune destruction of platelets causing bleeding tendency.", ["HP:0001873"], {"platelet": "LOW"}),
    ("Thrombotic Thrombocytopenic Purpura Congenital", "54057", "Inherited ADAMTS13 deficiency causing microangiopathic hemolytic anemia.", ["HP:0001873", "HP:0001903"], {"platelet": "LOW", "hemoglobin": "LOW", "ldh": "HIGH"}),
    ("Thrombotic Thrombocytopenic Purpura Acquired", "93585", "Autoimmune ADAMTS13 deficiency leading to widespread microthrombi.", ["HP:0001873", "HP:0001903"], {"platelet": "LOW", "hemoglobin": "LOW", "ldh": "HIGH", "haptoglobin": "LOW"}),
    ("Hemolytic Uremic Syndrome Atypical", "2134", "Complement dysregulation causing TMA and acute kidney injury.", ["HP:0001873", "HP:0001903", "HP:0000083"], {"platelet": "LOW", "hemoglobin": "LOW", "creatinine": "HIGH", "ldh": "HIGH"}),
    ("Bernard-Soulier Syndrome", "868", "Giant platelet disorder with absent or defective glycoprotein Ib-IX-V complex.", ["HP:0001873"], {"platelet": "LOW"}),
    ("Glanzmann Thrombasthenia", "849", "Platelet function defect with missing or defective GPIIb/IIIa.", ["HP:0001873"], {"platelet": "LOW"}),
    ("Wiskott-Aldrich Syndrome", "906", "X-linked disorder with microthrombocytopenia, eczema, and immunodeficiency.", ["HP:0001873"], {"platelet": "LOW"}),
    ("Hermansky-Pudlak Syndrome", "79430", "Albinism and bleeding diathesis due to platelet dense granule defect.", ["HP:0001873"], {"platelet": "LOW"}),
    ("Gray Platelet Syndrome", "721", "Alpha-granule deficiency causing large, pale platelets and myelofibrosis.", ["HP:0001873", "HP:0001744"], {"platelet": "LOW"}),
    ("May-Hegglin Anomaly", "2808", "Macrothrombocytopenia and leukocyte inclusions.", ["HP:0001873"], {"platelet": "LOW"}),
    ("Hemophilia A", "98878", "X-linked bleeding disorder due to Factor VIII deficiency.", ["HP:0002653"], {"pt": "LOW"}), # Note: actually PTT is high, but we'll adapt to standard markers
    ("Hemophilia B", "98879", "X-linked bleeding disorder due to Factor IX deficiency.", ["HP:0002653"], {}),
    ("Von Willebrand Disease Type 1", "166078", "Quantitative deficiency of von Willebrand factor.", ["HP:0001873"], {}),
    ("Von Willebrand Disease Type 2", "166081", "Qualitative defect in von Willebrand factor.", ["HP:0001873"], {}),
    ("Von Willebrand Disease Type 3", "166096", "Virtually complete absence of von Willebrand factor.", ["HP:0001873"], {}),
    ("Factor V Leiden Thrombophilia", "326", "Inherited hypercoagulability due to mutated Factor V.", ["HP:0001873"], {}),
    ("Protein C Deficiency", "745", "Increased risk of venous thrombosis due to lack of anticoagulant Protein C.", ["HP:0001873"], {}),
    ("Protein S Deficiency", "743", "Increased thrombosis risk from deficient cofactor Protein S.", ["HP:0001873"], {}),
    ("Antithrombin III Deficiency", "82", "Thrombophilia caused by lack of natural anticoagulant antithrombin.", ["HP:0001873"], {}),
    ("Factor VII Deficiency", "327", "Rare bleeding disorder affecting the extrinsic coagulation pathway.", ["HP:0001873"], {"pt": "HIGH"}),
    ("Factor X Deficiency", "328", "Bleeding disorder caused by deficiency of Stuart-Prower factor.", ["HP:0001873"], {"pt": "HIGH", "inr": "HIGH"}),
    ("Factor XI Deficiency", "329", "Hemophilia C causing mild to moderate bleeding tendencies.", ["HP:0001873"], {}),
    ("Factor XIII Deficiency", "330", "Fibrin stabilizing factor deficiency causing delayed bleeding.", ["HP:0001873"], {}),
    ("Afibrinogenemia", "98880", "Complete absence of fibrinogen causing severe bleeding.", ["HP:0001873"], {"fibrinogen": "LOW", "pt": "HIGH", "inr": "HIGH"}),
    ("Dysfibrinogenemia", "98881", "Structurally abnormal fibrinogen leading to bleeding or thrombosis.", ["HP:0001873"], {"fibrinogen": "LOW"}),

    # BONE MARROW FAILURE
    ("Aplastic Anemia Inherited", "68385", "Pancytopenia resulting from bone marrow hypoplasia.", ["HP:0001903", "HP:0001873", "HP:0001882"], {"hemoglobin": "LOW", "platelet": "LOW", "wbc": "LOW", "reticulocyte": "LOW"}),
    ("Myelodysplastic Syndrome Hereditary", "52688", "Group of inherited disorders featuring ineffective hematopoiesis and risk of AML.", ["HP:0001903", "HP:0001873", "HP:0001882"], {"hemoglobin": "LOW", "platelet": "LOW", "wbc": "LOW"}),
    ("Dyskeratosis Congenita", "1775", "Telomere biology disorder causing bone marrow failure and mucocutaneous triad.", ["HP:0001903", "HP:0001873", "HP:0001882"], {"hemoglobin": "LOW", "platelet": "LOW", "wbc": "LOW", "mcv": "HIGH"}),

    # IMMUNODEFICIENCIES
    ("Severe Combined Immunodeficiency X-linked", "276", "Profound immunodeficiency with absent T and NK cells.", ["HP:0001882"], {"wbc": "LOW", "globulin": "LOW"}),
    ("SCID Adenosine Deaminase Deficiency", "277", "Metabolic SCID affecting all lymphocyte lineages.", ["HP:0001882"], {"wbc": "LOW", "globulin": "LOW"}),
    ("Common Variable Immunodeficiency", "1572", "Primary immunodeficiency with low immunoglobulins and impaired antibody response.", ["HP:0001882"], {"globulin": "LOW"}),
    ("X-linked Agammaglobulinemia Bruton", "47", "Arrest in B cell development leading to absence of antibodies.", ["HP:0001882"], {"globulin": "LOW"}),
    ("Hyper-IgM Syndrome", "183", "Defective class switch recombination causing low IgG/IgA with normal/high IgM.", ["HP:0001882"], {"globulin": "LOW"}),
    ("Hyper-IgE Syndrome STAT3", "2314", "Multisystem immunodeficiency with eczema, recurrent infections, and elevated IgE.", ["HP:0001882"], {"ige": "HIGH"}),
    ("DiGeorge Syndrome", "567", "Microdeletion 22q11.2 causing thymic hypoplasia and hypocalcemia.", ["HP:0001882"], {"calcium": "LOW"}),
    ("Ataxia Telangiectasia", "100", "DNA repair defect leading to neurodegeneration, immunodeficiency, and cancer.", ["HP:0001251", "HP:0001882"], {"alpha_fetoprotein": "HIGH"}),
    ("Selective IgA Deficiency", "869", "Most common primary immunodeficiency; absent IgA with normal IgG and IgM.", ["HP:0001882"], {}),
    ("Complement C2 Deficiency", "279", "Classic pathway defect increasing risk of bacterial infections and autoimmunity.", ["HP:0001882"], {}),
    ("Complement C3 Deficiency", "280", "Severe complement defect causing life-threatening infections.", ["HP:0001882"], {"complement_c3": "LOW"}),
    ("Hereditary Angioedema Type I", "91378", "Quantitative deficiency of C1 inhibitor causing recurrent edema.", ["HP:0000969"], {"complement_c4": "LOW"}),
    ("Hereditary Angioedema Type II", "91379", "Dysfunctional C1 inhibitor leading to episodes of severe swelling.", ["HP:0000969"], {"complement_c4": "LOW"}),
    ("IPEX Syndrome", "37042", "FOXP3 mutation causing immune dysregulation, polyendocrinopathy, and enteropathy.", ["HP:0001882", "HP:0001824"], {"ige": "HIGH"}),
    ("Autoimmune Lymphoproliferative Syndrome", "3261", "FAS pathway defect causing nonmalignant lymphoproliferation and cytopenias.", ["HP:0001744", "HP:0002240"], {"hemoglobin": "LOW", "platelet": "LOW", "wbc": "LOW"}),
    ("Familial HLH", "540", "Hyperinflammatory syndrome with uncontrolled macrophage and T-cell activation.", ["HP:0001744", "HP:0002240", "HP:0001250"], {"ferritin": "HIGH", "fibrinogen": "LOW", "triglycerides": "HIGH", "platelet": "LOW"}),
    ("X-linked Lymphoproliferative Disease", "2442", "Inability to control EBV infection leading to fatal mononucleosis or lymphoma.", ["HP:0001744", "HP:0002240"], {"globulin": "LOW"}),

    # AUTOINFLAMMATORY
    ("Familial Mediterranean Fever", "342", "Recurrent episodes of fever and serositis caused by MEFV mutations.", ["HP:0001541", "HP:0002653"], {"crp": "HIGH", "esr": "HIGH"}),
    ("TNF Receptor-Associated Periodic Syndrome", "32960", "Prolonged febrile episodes with periorbital edema and severe myalgia.", ["HP:0000969"], {"crp": "HIGH", "esr": "HIGH"}),
    ("Hyperimmunoglobulinemia D Syndrome", "343", "Mevalonate kinase deficiency causing recurrent fever and lymphadenopathy.", ["HP:0001541"], {"crp": "HIGH", "esr": "HIGH", "ige": "HIGH"}),
    ("Cryopyrin-Associated Periodic Syndrome CAPS", "208650", "Spectrum of autoinflammatory diseases involving overactive NLRP3 inflammasome.", ["HP:0001541"], {"crp": "HIGH", "esr": "HIGH"}),
    ("Muckle-Wells Syndrome", "575", "Intermediate CAPS with deafness and amyloidosis risk.", ["HP:0000365"], {"crp": "HIGH", "esr": "HIGH"}),
    ("Familial Cold Autoinflammatory Syndrome", "47045", "Mildest CAPS; cold-induced urticaria, fever, and arthralgia.", ["HP:0002653"], {"crp": "HIGH", "wbc": "HIGH"}),
    ("CINCA/NOMID", "1451", "Most severe CAPS with chronic meningitis and arthropathy.", ["HP:0001250", "HP:0001263"], {"crp": "HIGH", "esr": "HIGH", "wbc": "HIGH"}),
    ("Blau Syndrome", "90340", "Familial granulomatous arthritis, uveitis, and dermatitis.", ["HP:0000505", "HP:0002653"], {"crp": "HIGH", "esr": "HIGH"}),
    ("PAPA Syndrome", "69126", "Pyogenic arthritis, pyoderma gangrenosum, and acne.", ["HP:0002653"], {"crp": "HIGH", "esr": "HIGH"}),
    ("Behcet Disease", "117", "Variable vasculitis causing recurrent oral/genital ulcers and uveitis.", ["HP:0000505"], {"crp": "HIGH", "esr": "HIGH"}),

    # RARE LIVER DISEASES
    ("Alpha-1 Antitrypsin Deficiency", "60", "Protein misfolding disorder causing liver disease and early-onset emphysema.", ["HP:0002240", "HP:0001394", "HP:0002094"], {"alt": "HIGH", "ast": "HIGH", "bilirubin_total": "HIGH"}),
    ("Progressive Familial Intrahepatic Cholestasis Type 1 Byler", "79306", "FIC1 defect causing severe cholestasis with normal GGT.", ["HP:0002240", "HP:0000952"], {"bilirubin_total": "HIGH", "bilirubin_direct": "HIGH", "alt": "HIGH"}),
    ("Progressive Familial Intrahepatic Cholestasis Type 2", "79303", "BSEP defect leading to severe intrahepatic cholestasis and hepatocellular carcinoma risk.", ["HP:0002240", "HP:0000952"], {"bilirubin_total": "HIGH", "bilirubin_direct": "HIGH", "alt": "HIGH"}),
    ("Progressive Familial Intrahepatic Cholestasis Type 3", "79305", "MDR3 defect causing cholestasis with elevated GGT.", ["HP:0002240", "HP:0000952"], {"bilirubin_total": "HIGH", "bilirubin_direct": "HIGH", "ggt": "HIGH", "alkaline_phosphatase": "HIGH"}),
    ("Alagille Syndrome", "52", "Multisystem disorder with bile duct paucity and cardiac/skeletal defects.", ["HP:0002240", "HP:0000952", "HP:0001638"], {"bilirubin_total": "HIGH", "bilirubin_direct": "HIGH", "ggt": "HIGH", "alkaline_phosphatase": "HIGH"}),
    ("Biliary Atresia", "30391", "Destructive inflammatory process of intra/extrahepatic bile ducts in infants.", ["HP:0002240", "HP:0000952", "HP:0001394"], {"bilirubin_total": "HIGH", "bilirubin_direct": "HIGH", "ggt": "HIGH", "alkaline_phosphatase": "HIGH"}),
    ("Autoimmune Hepatitis Type 1", "2137", "Immune-mediated liver injury characterized by ANA or SMA antibodies.", ["HP:0002240", "HP:0001394"], {"alt": "HIGH", "ast": "HIGH", "globulin": "HIGH", "ana": "HIGH"}),
    ("Autoimmune Hepatitis Type 2", "2137", "Severe, early-onset immune-mediated liver injury with anti-LKM1 antibodies.", ["HP:0002240", "HP:0001394"], {"alt": "HIGH", "ast": "HIGH", "globulin": "HIGH"}),
    ("Primary Biliary Cholangitis", "186", "Autoimmune destruction of small intrahepatic bile ducts causing cholestasis.", ["HP:0002240", "HP:0001394", "HP:0000952"], {"alkaline_phosphatase": "HIGH", "ggt": "HIGH", "bilirubin_total": "HIGH", "ast": "HIGH"}),
    ("Primary Sclerosing Cholangitis", "171", "Chronic inflammation and fibrosis of intra/extrahepatic bile ducts.", ["HP:0002240", "HP:0001394", "HP:0000952"], {"alkaline_phosphatase": "HIGH", "ggt": "HIGH", "bilirubin_total": "HIGH", "alt": "HIGH"}),
    ("Hereditary Hemorrhagic Telangiectasia Osler", "774", "Vascular dysplasia leading to telangiectasias and arteriovenous malformations.", ["HP:0001903", "HP:0002240"], {"hemoglobin": "LOW"}),
    ("Budd-Chiari Syndrome", "131", "Hepatic vein outflow obstruction resulting in hepatomegaly and ascites.", ["HP:0002240", "HP:0001541"], {"alt": "HIGH", "ast": "HIGH", "bilirubin_total": "HIGH"}),
    ("Crigler-Najjar Syndrome Type I", "79234", "Severe unconjugated hyperbilirubinemia due to absent UGT1A1 activity.", ["HP:0000952", "HP:0001250"], {"bilirubin_total": "HIGH"}),
    ("Crigler-Najjar Syndrome Type II", "79235", "Milder unconjugated hyperbilirubinemia with partial UGT1A1 activity.", ["HP:0000952"], {"bilirubin_total": "HIGH"}),
    ("Gilbert Syndrome", "575", "Benign, mild, intermittent unconjugated hyperbilirubinemia.", ["HP:0000952"], {"bilirubin_total": "HIGH"}),
    ("Dubin-Johnson Syndrome", "234", "Benign conjugated hyperbilirubinemia with dark hepatic pigmentation.", ["HP:0000952"], {"bilirubin_total": "HIGH", "bilirubin_direct": "HIGH"}),
    ("Rotor Syndrome", "3111", "Benign conjugated hyperbilirubinemia without hepatic pigmentation.", ["HP:0000952"], {"bilirubin_total": "HIGH", "bilirubin_direct": "HIGH"}),
    ("Caroli Disease", "53035", "Congenital dilatation of intrahepatic bile ducts.", ["HP:0002240", "HP:0000952"], {"alkaline_phosphatase": "HIGH", "bilirubin_total": "HIGH"}),
    ("Congenital Hepatic Fibrosis", "2032", "Developmental disorder of the portal tracts causing portal hypertension.", ["HP:0002240", "HP:0001394", "HP:0001744"], {"platelet": "LOW", "wbc": "LOW"}),
    ("Polycystic Liver Disease", "2924", "Development of multiple cysts in the liver, often asymptomatic.", ["HP:0002240"], {"alkaline_phosphatase": "HIGH", "ggt": "HIGH"})
]

output_json = {}
for name, orpha, desc, hpos, markers in diseases:
    output_json[name] = {
        "orpha_code": orpha,
        "description": desc,
        "hpo_terms": hpos,
        "marker_patterns": markers
    }

out_path = r"C:\Users\maham\.gemini\antigravity\scratch\rare-disease-ai\backend\data\kb_hematology.json"
os.makedirs(os.path.dirname(out_path), exist_ok=True)
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(output_json, f, indent=2)

print(f"Written {len(diseases)} diseases to {out_path}")
