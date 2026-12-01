"""Build data/manifest.json with 100+ public-domain US government medical PDFs."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "manifest.json"

LICENSE = "US government work — public domain (CDC / NIH / NIDDK / NHLBI / FDA)"


def entry(doc_id: str, title: str, url: str, agency: str, topics: list[str]) -> dict:
    return {
        "id": doc_id,
        "title": title,
        "url": url,
        "agency": agency,
        "license": LICENSE,
        "topics": topics,
        "filename": f"{doc_id}.pdf",
    }


def niddk(path: str) -> str:
    return f"https://www.niddk.nih.gov/-/media/Files/{path}"


def vis(name: str) -> str:
    return f"https://www.cdc.gov/vaccines/hcp/vis/vis-statements/{name}.pdf"


def main() -> None:
    docs: list[dict] = []

    # --- NIDDK diabetes / kidney / digestive / urologic patient education ---
    niddk_docs = [
        ("niddk-4-steps-diabetes", "4 Steps to Manage Your Diabetes for Life",
         "Health-Information/Health-Professionals/Diabetes/health-care-professionals/4StepsToManageDiabetes-English_508.pdf",
         ["diabetes"]),
        ("niddk-eating-diabetes", "What I need to know about Eating and Diabetes",
         "Diabetes/Eating_Diabetes_508.pdf", ["diabetes", "nutrition"]),
        ("niddk-diabetes-abcs", "The ABCs of Diabetes",
         "Diabetes/Diabetes_ABCs_508.pdf", ["diabetes"]),
        ("niddk-hypoglycemia", "Hypoglycemia",
         "Diabetes/hypoglycemia_508.pdf", ["diabetes"]),
        ("niddk-diabetes-kidney", "Diabetes and Kidney Disease",
         "Diabetes/Diabetes_Kidney_Disease_508.pdf", ["diabetes", "kidney"]),
        ("niddk-prevent-diabetes", "Am I at Risk for Type 2 Diabetes?",
         "Diabetes/riskfortype2diabetes_508.pdf", ["diabetes"]),
        ("niddk-insulin", "Insulin Resistance and Prediabetes",
         "Diabetes/insulin_resistance_508.pdf", ["diabetes"]),
        ("niddk-diabetes-eye", "Diabetic Eye Disease",
         "Diabetes/diabetic_eye_disease_508.pdf", ["diabetes"]),
        ("niddk-diabetes-nerves", "Diabetic Neuropathy",
         "Diabetes/neuropathy_508.pdf", ["diabetes"]),
        ("niddk-gestational", "Gestational Diabetes",
         "Diabetes/gestational_diabetes_508.pdf", ["diabetes"]),
        ("niddk-digestive-system", "The Digestive System and How It Works",
         "Digestive-Diseases/Digestive_System_508.pdf", ["digestive"]),
        ("niddk-diarrhea", "What I need to know about Diarrhea",
         "Digestive-Diseases/wintkadiarrhea_508.pdf", ["digestive"]),
        ("niddk-lactose", "What I need to know about Lactose Intolerance",
         "Digestive-Diseases/lactoseintolerance_508.pdf", ["digestive"]),
        ("niddk-gerd", "Acid Reflux (GER & GERD) in Adults",
         "Digestive-Diseases/gerd_adults_508.pdf", ["digestive"]),
        ("niddk-constipation", "Constipation",
         "Digestive-Diseases/Constipation_508.pdf", ["digestive"]),
        ("niddk-ibs", "Irritable Bowel Syndrome",
         "Digestive-Diseases/ibs_508.pdf", ["digestive"]),
        ("niddk-celiac", "Celiac Disease",
         "Digestive-Diseases/celiac_508.pdf", ["digestive"]),
        ("niddk-crohns", "Crohn's Disease",
         "Digestive-Diseases/crohns_508.pdf", ["digestive"]),
        ("niddk-ulcerative-colitis", "Ulcerative Colitis",
         "Digestive-Diseases/ulcerative_colitis_508.pdf", ["digestive"]),
        ("niddk-gallstones", "Gallstones",
         "Digestive-Diseases/gallstones_508.pdf", ["digestive"]),
        ("niddk-hepatitis-c", "Hepatitis C",
         "Digestive-Diseases/hepc_508.pdf", ["digestive", "liver"]),
        ("niddk-cirrhosis", "Cirrhosis",
         "Digestive-Diseases/cirrhosis_508.pdf", ["digestive", "liver"]),
        ("niddk-pancreatitis", "Pancreatitis",
         "Digestive-Diseases/pancreatitis_508.pdf", ["digestive"]),
        ("niddk-barretts", "Barrett's Esophagus",
         "Digestive-Diseases/Barretts_Esophagus_508.pdf", ["digestive"]),
        ("niddk-diverticular", "Diverticular Disease",
         "Digestive-Diseases/diverticulosis_508.pdf", ["digestive"]),
        ("niddk-gas", "Gas in the Digestive Tract",
         "Digestive-Diseases/gas_508.pdf", ["digestive"]),
        ("niddk-indigestion", "Indigestion (Dyspepsia)",
         "Digestive-Diseases/dyspepsia_508.pdf", ["digestive"]),
        ("niddk-hemorrhoids", "Hemorrhoids",
         "Digestive-Diseases/hemorrhoids_508.pdf", ["digestive"]),
        ("niddk-kidneys-work", "Your Kidneys and How They Work",
         "Kidney-Disease/yourkidneys_508.pdf", ["kidney"]),
        ("niddk-ckd", "Chronic Kidney Disease",
         "Kidney-Disease/about-chronic-kidney-disease_508.pdf", ["kidney"]),
        ("niddk-kidney-failure", "Kidney Failure",
         "Kidney-Disease/Kidney_Failure_What_to_Expect_508.pdf", ["kidney"]),
        ("niddk-dialysis", "Hemodialysis",
         "Kidney-Disease/hemodialysis_508.pdf", ["kidney"]),
        ("niddk-peritoneal", "Peritoneal Dialysis",
         "Kidney-Disease/peritoneal_508.pdf", ["kidney"]),
        ("niddk-kidney-stones", "Kidney Stones",
         "Kidney-Disease/Kidney_Stones_508.pdf", ["kidney"]),
        ("niddk-glomerular", "Glomerular Diseases",
         "Kidney-Disease/glomerular_diseases_508.pdf", ["kidney"]),
        ("niddk-pkd", "Polycystic Kidney Disease",
         "Kidney-Disease/polycystic_kidney_disease_508.pdf", ["kidney"]),
        ("niddk-uti", "Urinary Tract Infection in Adults",
         "Urologic-Diseases/uti_adults_508.pdf", ["urologic"]),
        ("niddk-bladder-women", "What I need to know about Bladder Control for Women",
         "Urologic-Diseases/bcw_508.pdf", ["urologic"]),
        ("niddk-prostate", "Prostate Problems",
         "Urologic-Diseases/prostate_problems_508.pdf", ["urologic"]),
        ("niddk-bph", "Prostate Enlargement (BPH)",
         "Urologic-Diseases/prostate_enlargement_bph_508.pdf", ["urologic"]),
        ("niddk-erectile", "Erectile Dysfunction",
         "Urologic-Diseases/erectile_dysfunction_508.pdf", ["urologic"]),
        ("niddk-interstitial-cystitis", "Interstitial Cystitis",
         "Urologic-Diseases/interstitial_cystitis_508.pdf", ["urologic"]),
        ("niddk-weight-health", "Health Risks of Overweight and Obesity",
         "Weight-Management/health_risks_overweight_508.pdf", ["nutrition", "obesity"]),
        ("niddk-weight-loss", "Choosing a Safe and Successful Weight-loss Program",
         "Weight-Management/choosing_safe_program_508.pdf", ["nutrition", "obesity"]),
        ("niddk-bariatric", "Bariatric Surgery",
         "Weight-Management/bariatric_surgery_508.pdf", ["obesity"]),
        ("niddk-gout", "Gout",
         "Kidney-Disease/gout_508.pdf", ["kidney"]),
        ("niddk-anemia-ckd", "Anemia in Chronic Kidney Disease",
         "Kidney-Disease/anemia_ckd_508.pdf", ["kidney"]),
        ("niddk-nutrition-ckd", "Nutrition for Advanced Chronic Kidney Disease in Adults",
         "Kidney-Disease/nutrition_advanced_ckd_508.pdf", ["kidney", "nutrition"]),
        ("niddk-eating-ckd", "Eating Right for Kidney Health",
         "Kidney-Disease/eating_right_508.pdf", ["kidney", "nutrition"]),
        ("niddk-fatty-liver", "Nonalcoholic Fatty Liver Disease (NAFLD) & NASH",
         "Digestive-Diseases/nafld_nash_508.pdf", ["liver"]),
    ]
    for doc_id, title, path, topics in niddk_docs:
        docs.append(entry(doc_id, title, niddk(path), "NIDDK/NIH", topics))

    # --- CDC Vaccine Information Statements (stable public PDFs) ---
    vis_docs = [
        ("cdc-vis-flu", "Influenza (Flu) Vaccine VIS", "flu", ["vaccines", "influenza"]),
        ("cdc-vis-covid", "COVID-19 Vaccine VIS", "covid-19", ["vaccines", "covid"]),
        ("cdc-vis-mmr", "MMR Vaccine VIS", "mmr", ["vaccines"]),
        ("cdc-vis-tdap", "Tdap Vaccine VIS", "tdap", ["vaccines"]),
        ("cdc-vis-td", "Td Vaccine VIS", "td", ["vaccines"]),
        ("cdc-vis-varicella", "Varicella (Chickenpox) Vaccine VIS", "varicella", ["vaccines"]),
        ("cdc-vis-shingles", "Recombinant Zoster (Shingles) Vaccine VIS", "shingles-recombinant", ["vaccines"]),
        ("cdc-vis-hep-a", "Hepatitis A Vaccine VIS", "hep-a", ["vaccines", "liver"]),
        ("cdc-vis-hep-b", "Hepatitis B Vaccine VIS", "hep-b", ["vaccines", "liver"]),
        ("cdc-vis-hib", "Hib Vaccine VIS", "hib", ["vaccines"]),
        ("cdc-vis-hpv", "HPV Vaccine VIS", "hpv", ["vaccines"]),
        ("cdc-vis-ipv", "Polio Vaccine VIS", "ipv", ["vaccines"]),
        ("cdc-vis-mening", "Meningococcal ACWY Vaccine VIS", "mening", ["vaccines"]),
        ("cdc-vis-meningb", "Meningococcal B Vaccine VIS", "mening-serogroupb", ["vaccines"]),
        ("cdc-vis-pcv", "Pneumococcal Conjugate Vaccine VIS", "pcv", ["vaccines"]),
        ("cdc-vis-ppsv", "Pneumococcal Polysaccharide Vaccine VIS", "ppv", ["vaccines"]),
        ("cdc-vis-rotavirus", "Rotavirus Vaccine VIS", "rotavirus", ["vaccines"]),
        ("cdc-vis-rsv", "RSV Vaccine VIS", "rsv", ["vaccines"]),
        ("cdc-vis-dtap", "DTaP Vaccine VIS", "dtap", ["vaccines"]),
        ("cdc-vis-multi", "Multi-vaccine VIS", "multi", ["vaccines"]),
        ("cdc-vis-adenovirus", "Adenovirus Vaccine VIS", "adenovirus", ["vaccines"]),
        ("cdc-vis-anthrax", "Anthrax Vaccine VIS", "anthrax", ["vaccines"]),
        ("cdc-vis-cholera", "Cholera Vaccine VIS", "cholera", ["vaccines"]),
        ("cdc-vis-japanese-encephalitis", "Japanese Encephalitis Vaccine VIS", "je-ixiaro", ["vaccines"]),
        ("cdc-vis-rabies", "Rabies Vaccine VIS", "rabies", ["vaccines"]),
        ("cdc-vis-typhoid", "Typhoid Vaccine VIS", "typhoid", ["vaccines"]),
        ("cdc-vis-yellow-fever", "Yellow Fever Vaccine VIS", "yf", ["vaccines"]),
        ("cdc-vis-smallpox", "Smallpox/Monkeypox Vaccine VIS", "smallpox-monkeypox", ["vaccines"]),
        ("cdc-vis-denvaxia", "Dengue Vaccine VIS", "dengue", ["vaccines"]),
        ("cdc-vis-mmrv", "MMRV Vaccine VIS", "mmrv", ["vaccines"]),
    ]
    for doc_id, title, slug, topics in vis_docs:
        docs.append(entry(doc_id, title, vis(slug), "CDC", topics))

    # --- CDC flu / chronic disease fact sheets ---
    cdc_extra = [
        ("cdc-treating-flu", "Treating Influenza (Flu)",
         "https://www.cdc.gov/flu/media/pdfs/2024/09/treating-influenza.pdf",
         ["influenza", "asthma", "diabetes"]),
        ("cdc-flu-recommendations-2025", "ACIP Influenza Vaccine Recommendations Summary 2025-26",
         "https://www.cdc.gov/flu/media/pdfs/2025-2026-summary-of-recommendations.pdf",
         ["influenza", "vaccines"]),
        ("cdc-protect-circle-life", "Protect the Circle of Life Flu Fact Sheet",
         "https://www.cdc.gov/flu-resources/media/pdfs/2024/07/protect_circle_life_factsheet.pdf",
         ["influenza"]),
        ("cdc-handwashing", "When and How to Wash Your Hands",
         "https://www.cdc.gov/handwashing/pdf/hand-washing-poster.pdf",
         ["prevention"]),
        ("cdc-bp-facts", "High Blood Pressure Fact Sheet",
         "https://www.cdc.gov/bloodpressure/docs/ConsumerEd_HBP.pdf",
         ["hypertension"]),
        ("cdc-diabetes-report-card", "Diabetes Report Card Fact Sheet",
         "https://www.cdc.gov/diabetes/pdfs/library/Diabetes-Report-Card-2014.pdf",
         ["diabetes"]),
        ("cdc-asthma-facts", "Asthma Facts",
         "https://www.cdc.gov/asthma/pdfs/asthma_facts_program_grantees.pdf",
         ["asthma"]),
        ("cdc-copd-facts", "COPD Fact Sheet",
         "https://www.cdc.gov/copd/pdfs/copd_factsheet.pdf",
         ["copd", "asthma"]),
        ("cdc-stroke-facts", "Stroke Fact Sheet",
         "https://www.cdc.gov/stroke/docs/consumered_stroke.pdf",
         ["stroke", "hypertension"]),
        ("cdc-heart-disease-facts", "Heart Disease Fact Sheet",
         "https://www.cdc.gov/heartdisease/docs/consumered_heartdisease.pdf",
         ["heart", "hypertension"]),
        ("cdc-sodium-facts", "Sodium Fact Sheet",
         "https://www.cdc.gov/salt/pdfs/sodium_role_processed.pdf",
         ["nutrition", "hypertension"]),
        ("cdc-obesity-facts", "Adult Obesity Facts",
         "https://www.cdc.gov/obesity/downloads/obesity_toolkit_factsheet.pdf",
         ["obesity"]),
        ("cdc-physical-activity", "Physical Activity Facts",
         "https://www.cdc.gov/physicalactivity/downloads/healthy-people-physical-activity.pdf",
         ["nutrition"]),
        ("cdc-smoking-facts", "Health Effects of Cigarette Smoking",
         "https://www.cdc.gov/tobacco/data_statistics/fact_sheets/health_effects/effects_cig_smoking/pdfs/cigarette-smoking-fact-sheet.pdf",
         ["prevention"]),
        ("cdc-colorectal", "Colorectal Cancer Screening Fact Sheet",
         "https://www.cdc.gov/cancer/colorectal/pdf/colorectal-cancer-screening-fact-sheet-508.pdf",
         ["cancer"]),
        ("cdc-breast-cancer", "Breast Cancer Screening Fact Sheet",
         "https://www.cdc.gov/cancer/breast/pdf/breast-cancer-screening-fact-sheet-508.pdf",
         ["cancer"]),
        ("cdc-cervical-cancer", "Cervical Cancer Screening Fact Sheet",
         "https://www.cdc.gov/cancer/cervical/pdf/cervical-cancer-screening-fact-sheet-508.pdf",
         ["cancer"]),
        ("cdc-skin-cancer", "Skin Cancer Fact Sheet",
         "https://www.cdc.gov/cancer/skin/pdf/skincancerfactsheet.pdf",
         ["cancer"]),
        ("cdc-oral-health", "Oral Health Fact Sheet",
         "https://www.cdc.gov/oralhealth/publications/factsheets/dental_caries.htm.pdf",
         ["prevention"]),
    ]
    for doc_id, title, url, topics in cdc_extra:
        docs.append(entry(doc_id, title, url, "CDC", topics))

    # --- NHLBI / NIH heart-lung education ---
    nhlbi = [
        ("nhlbi-dash", "Your Guide to Lowering Your Blood Pressure With DASH",
         "https://www.nhlbi.nih.gov/files/docs/public/heart/new_dash.pdf",
         ["hypertension", "nutrition"]),
        ("nhlbi-healthy-heart", "Your Guide to a Healthy Heart",
         "https://www.nhlbi.nih.gov/files/docs/public/heart/healthy_heart.pdf",
         ["heart"]),
        ("nhlbi-lower-cholesterol", "Your Guide to Lowering Your Cholesterol With TLC",
         "https://www.nhlbi.nih.gov/files/docs/public/heart/chol_tlc.pdf",
         ["heart", "nutrition"]),
        ("nhlbi-live-healthier", "Your Guide to Living Well With Heart Disease",
         "https://www.nhlbi.nih.gov/files/docs/public/heart/living_well.pdf",
         ["heart"]),
        ("nhlbi-physical-activity", "Your Guide to Physical Activity and Your Heart",
         "https://www.nhlbi.nih.gov/files/docs/public/heart/phy_active.pdf",
         ["heart", "nutrition"]),
        ("nhlbi-asthma-action", "Asthma Action Plan",
         "https://www.nhlbi.nih.gov/files/docs/public/lung/asthma_actplan.pdf",
         ["asthma"]),
        ("nhlbi-asthma-guide", "So You Have Asthma: A Guide for Patients",
         "https://www.nhlbi.nih.gov/files/docs/public/lung/SoYouHaveAsthma_Poster-FINAL-508.pdf",
         ["asthma"]),
        ("nhlbi-copd", "COPD: Learn More Breathe Better",
         "https://www.nhlbi.nih.gov/files/docs/public/lung/copd-atrisk.pdf",
         ["copd"]),
        ("nhlbi-sleep", "Your Guide to Healthy Sleep",
         "https://www.nhlbi.nih.gov/files/docs/public/sleep/healthy_sleep.pdf",
         ["sleep"]),
        ("nhlbi-overweight", "Aim for a Healthy Weight",
         "https://www.nhlbi.nih.gov/files/docs/public/heart/aim_hwt.pdf",
         ["obesity", "nutrition"]),
    ]
    for doc_id, title, url, topics in nhlbi:
        docs.append(entry(doc_id, title, url, "NHLBI/NIH", topics))

    # --- NIH ODS / dietary supplements & nutrition ---
    ods = [
        ("ods-vitamin-d", "Vitamin D Fact Sheet for Consumers",
         "https://ods.od.nih.gov/pdf/factsheets/VitaminD-Consumer.pdf",
         ["nutrition"]),
        ("ods-vitamin-c", "Vitamin C Fact Sheet for Consumers",
         "https://ods.od.nih.gov/pdf/factsheets/VitaminC-Consumer.pdf",
         ["nutrition"]),
        ("ods-vitamin-b12", "Vitamin B12 Fact Sheet for Consumers",
         "https://ods.od.nih.gov/pdf/factsheets/VitaminB12-Consumer.pdf",
         ["nutrition"]),
        ("ods-calcium", "Calcium Fact Sheet for Consumers",
         "https://ods.od.nih.gov/pdf/factsheets/Calcium-Consumer.pdf",
         ["nutrition"]),
        ("ods-iron", "Iron Fact Sheet for Consumers",
         "https://ods.od.nih.gov/pdf/factsheets/Iron-Consumer.pdf",
         ["nutrition"]),
        ("ods-folate", "Folate Fact Sheet for Consumers",
         "https://ods.od.nih.gov/pdf/factsheets/Folate-Consumer.pdf",
         ["nutrition"]),
        ("ods-magnesium", "Magnesium Fact Sheet for Consumers",
         "https://ods.od.nih.gov/pdf/factsheets/Magnesium-Consumer.pdf",
         ["nutrition"]),
        ("ods-omega3", "Omega-3 Fatty Acids Fact Sheet for Consumers",
         "https://ods.od.nih.gov/pdf/factsheets/Omega3FattyAcids-Consumer.pdf",
         ["nutrition"]),
        ("ods-zinc", "Zinc Fact Sheet for Consumers",
         "https://ods.od.nih.gov/pdf/factsheets/Zinc-Consumer.pdf",
         ["nutrition"]),
        ("ods-probiotics", "Probiotics Fact Sheet for Consumers",
         "https://ods.od.nih.gov/pdf/factsheets/Probiotics-Consumer.pdf",
         ["nutrition", "digestive"]),
        ("ods-multivitamin", "Multivitamin/mineral Supplements Fact Sheet for Consumers",
         "https://ods.od.nih.gov/pdf/factsheets/MVMS-Consumer.pdf",
         ["nutrition"]),
        ("ods-vitamin-a", "Vitamin A Fact Sheet for Consumers",
         "https://ods.od.nih.gov/pdf/factsheets/VitaminA-Consumer.pdf",
         ["nutrition"]),
        ("ods-vitamin-e", "Vitamin E Fact Sheet for Consumers",
         "https://ods.od.nih.gov/pdf/factsheets/VitaminE-Consumer.pdf",
         ["nutrition"]),
        ("ods-vitamin-k", "Vitamin K Fact Sheet for Consumers",
         "https://ods.od.nih.gov/pdf/factsheets/VitaminK-Consumer.pdf",
         ["nutrition"]),
        ("ods-potassium", "Potassium Fact Sheet for Consumers",
         "https://ods.od.nih.gov/pdf/factsheets/Potassium-Consumer.pdf",
         ["nutrition"]),
        ("ods-selenium", "Selenium Fact Sheet for Consumers",
         "https://ods.od.nih.gov/pdf/factsheets/Selenium-Consumer.pdf",
         ["nutrition"]),
        ("ods-iodine", "Iodine Fact Sheet for Consumers",
         "https://ods.od.nih.gov/pdf/factsheets/Iodine-Consumer.pdf",
         ["nutrition"]),
        ("ods-fiber", "Dietary Fiber? (Dietary Supplements for Weight Loss related)",
         "https://ods.od.nih.gov/pdf/factsheets/WeightLoss-Consumer.pdf",
         ["nutrition", "obesity"]),
    ]
    for doc_id, title, url, topics in ods:
        docs.append(entry(doc_id, title, url, "NIH ODS", topics))

    # Deduplicate by id
    seen: set[str] = set()
    unique: list[dict] = []
    for d in docs:
        if d["id"] in seen:
            continue
        seen.add(d["id"])
        unique.append(d)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(unique, indent=2), encoding="utf-8")
    print(f"Wrote {len(unique)} documents to {OUT}")


if __name__ == "__main__":
    main()