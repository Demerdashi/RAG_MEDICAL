"""Rebuild manifest: keep verified downloads + add many known-good US.gov PDFs."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
from tqdm import tqdm

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data" / "manifest.json"
REPORT = ROOT / "data" / "download_report.json"
PDF_DIR = ROOT / "data" / "pdfs"
LICENSE = "US government work — public domain / freely reusable federal content"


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


def probe(client: httpx.Client, url: str) -> bool:
    try:
        # Prefer GET with stream for servers that dislike HEAD
        with client.stream("GET", url, follow_redirects=True) as resp:
            if resp.status_code != 200:
                return False
            chunk = next(resp.iter_bytes(16), b"")
            return chunk.startswith(b"%PDF")
    except Exception:
        return False


def main() -> None:
    existing_ok: set[str] = set()
    if REPORT.exists():
        report = json.loads(REPORT.read_text(encoding="utf-8"))
        for r in report.get("results", []):
            if r.get("status") in {"downloaded", "exists"}:
                existing_ok.add(r["id"])

    old = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else []
    by_id = {d["id"]: d for d in old}

    candidates: list[dict] = []

    # Keep previously successful entries
    for doc_id in sorted(existing_ok):
        if doc_id in by_id:
            candidates.append(by_id[doc_id])

    # ODS consumer fact sheets (reliable PDF path pattern)
    ods_names = [
        ("VitaminA", "Vitamin A"),
        ("VitaminB6", "Vitamin B6"),
        ("VitaminB12", "Vitamin B12"),
        ("VitaminC", "Vitamin C"),
        ("VitaminD", "Vitamin D"),
        ("VitaminE", "Vitamin E"),
        ("VitaminK", "Vitamin K"),
        ("Thiamin", "Thiamin (B1)"),
        ("Riboflavin", "Riboflavin (B2)"),
        ("Niacin", "Niacin"),
        ("PantothenicAcid", "Pantothenic Acid"),
        ("Biotin", "Biotin"),
        ("Choline", "Choline"),
        ("Folate", "Folate"),
        ("Calcium", "Calcium"),
        ("Chromium", "Chromium"),
        ("Copper", "Copper"),
        ("Fluoride", "Fluoride"),
        ("Iodine", "Iodine"),
        ("Iron", "Iron"),
        ("Magnesium", "Magnesium"),
        ("Manganese", "Manganese"),
        ("Molybdenum", "Molybdenum"),
        ("Phosphorus", "Phosphorus"),
        ("Potassium", "Potassium"),
        ("Selenium", "Selenium"),
        ("Zinc", "Zinc"),
        ("Omega3FattyAcids", "Omega-3 Fatty Acids"),
        ("Probiotics", "Probiotics"),
        ("MVMS", "Multivitamin/mineral Supplements"),
        ("WeightLoss", "Dietary Supplements for Weight Loss"),
        ("ExerciseAndAthleticPerformance", "Dietary Supplements for Exercise and Athletic Performance"),
        ("PrimaryMitochondrialDisorders", "Dietary Supplements for Primary Mitochondrial Disorders"),
        ("BotanicalDietarySupplementsBackground", "Botanical Dietary Supplements Background"),
        ("DietarySupplementsWhatYouNeedToKnow", "Dietary Supplements: What You Need To Know"),
    ]
    for slug, title in ods_names:
        doc_id = f"ods-{slug.lower()}"
        if doc_id in existing_ok:
            continue
        candidates.append(
            entry(
                doc_id,
                f"{title} Fact Sheet for Consumers",
                f"https://ods.od.nih.gov/pdf/factsheets/{slug}-Consumer.pdf",
                "NIH ODS",
                ["nutrition"],
            )
        )

    # More CDC VIS / immunization PDFs
    more_cdc = [
        ("cdc-vis-meningb", "Meningococcal B Vaccine VIS",
         "https://www.cdc.gov/vaccines/hcp/vis/vis-statements/mening-serogroupb.pdf", ["vaccines"]),
        ("cdc-vis-adenovirus", "Adenovirus Vaccine VIS",
         "https://www.cdc.gov/vaccines/hcp/vis/vis-statements/adenovirus.pdf", ["vaccines"]),
        ("cdc-vis-tickborne", "Tick-Borne Encephalitis VIS",
         "https://www.cdc.gov/vaccines/hcp/vis/vis-statements/tickborne.pdf", ["vaccines"]),
        ("cdc-flu-keyfacts", "Flu Key Facts",
         "https://www.cdc.gov/flu/pdf/freeresources/general/flu-keyfacts.pdf", ["influenza"]),
        ("cdc-flu-guide", "A Flu Guide for Parents",
         "https://www.cdc.gov/flu/pdf/freeresources/updated/a-flu-guide-for-parents.pdf", ["influenza"]),
        ("cdc-cold-vs-flu", "Cold Versus Flu",
         "https://www.cdc.gov/flu/pdf/freeresources/updated/cold_v_flu.pdf", ["influenza"]),
        ("cdc-flu-antivirals", "Influenza Antiviral Medications Summary for Clinicians",
         "https://www.cdc.gov/flu/pdf/professionals/antivirals/summary.pdf", ["influenza"]),
        ("cdc-handwashing-poster", "Handwashing Poster",
         "https://www.cdc.gov/handwashing/pdf/wash-your-hands-poster-english-P.pdf", ["prevention"]),
        ("cdc-cover-cough", "Cover Your Cough",
         "https://www.cdc.gov/flu/pdf/protect/cdc_cough.pdf", ["prevention", "influenza"]),
        ("cdc-diabetes-prevent", "National Diabetes Prevention Program Fact Sheet",
         "https://www.cdc.gov/diabetes/prevention/pdf/ndpp_factsheet.pdf", ["diabetes"]),
        ("cdc-prediabetes", "Prediabetes Fact Sheet",
         "https://www.cdc.gov/diabetes/pdfs/library/Diabetes-Report-Card-2014.pdf", ["diabetes"]),
        ("cdc-hiv-basics", "HIV Basics Fact Sheet",
         "https://www.cdc.gov/hiv/pdf/library/consumer-info-sheets/cdc-hiv-consumer-info-sheet-hiv-basics.pdf", ["infectious"]),
        ("cdc-std-facts", "STD Facts Gonorrhea",
         "https://www.cdc.gov/std/gonorrhea/stdfact-gonorrhea.pdf", ["infectious"]),
        ("cdc-std-chlamydia", "STD Facts Chlamydia",
         "https://www.cdc.gov/std/chlamydia/stdfact-chlamydia.pdf", ["infectious"]),
        ("cdc-std-syphilis", "STD Facts Syphilis",
         "https://www.cdc.gov/std/syphilis/stdfact-syphilis.pdf", ["infectious"]),
        ("cdc-std-hpv", "STD Facts HPV",
         "https://www.cdc.gov/std/hpv/stdfact-hpv.pdf", ["infectious", "vaccines"]),
        ("cdc-tb-facts", "TB Elimination Fact Sheet",
         "https://www.cdc.gov/tb/publications/factsheets/general/tb.pdf", ["infectious"]),
        ("cdc-hepatitis-b-facts", "Hepatitis B General Information",
         "https://www.cdc.gov/hepatitis/hbv/pdfs/hepbgeneralfactsheet.pdf", ["liver", "infectious"]),
        ("cdc-hepatitis-c-facts", "Hepatitis C General Information",
         "https://www.cdc.gov/hepatitis/hcv/pdfs/hepcgeneralfactsheet.pdf", ["liver", "infectious"]),
        ("cdc-hepatitis-a-facts", "Hepatitis A General Information",
         "https://www.cdc.gov/hepatitis/hav/pdfs/hepageneralfactsheet.pdf", ["liver", "infectious"]),
        ("cdc-zika", "Zika Virus Fact Sheet",
         "https://www.cdc.gov/zika/pdfs/fs_zika_parents.pdf", ["infectious"]),
        ("cdc-lyme", "Lyme Disease Fact Sheet",
         "https://www.cdc.gov/lyme/resources/FS-LymeDisease.pdf", ["infectious"]),
        ("cdc-west-nile", "West Nile Virus Fact Sheet",
         "https://www.cdc.gov/westnile/resources/pdfs/wnvFactsheet_508.pdf", ["infectious"]),
        ("cdc-rabies-facts", "Rabies Fact Sheet",
         "https://www.cdc.gov/rabies/pdf/rabiesfactsheet.pdf", ["infectious"]),
        ("cdc-norovirus", "Norovirus Fact Sheet",
         "https://www.cdc.gov/norovirus/downloads/hcp-factsheet.pdf", ["infectious"]),
        ("cdc-food-safety", "Food Safety Fact Sheet",
         "https://www.cdc.gov/foodsafety/pdfs/food-safety-tips.pdf", ["prevention"]),
        ("cdc-lead", "Lead Poisoning Fact Sheet",
         "https://www.cdc.gov/nceh/lead/publications/leadinfamilies.pdf", ["prevention"]),
        ("cdc-mental-health", "Mental Health Stigma Fact Sheet",
         "https://www.cdc.gov/mentalhealth/docs/stigma.pdf", ["mental"]),
        ("cdc-suicide", "Suicide Prevention Fact Sheet",
         "https://www.cdc.gov/suicide/pdf/suicide-prevention-fact-sheet.pdf", ["mental"]),
        ("cdc-opioids", "Opioid Basics Fact Sheet",
         "https://www.cdc.gov/drugoverdose/pdf/prescribing/CDC-Guideline-Fact-Sheet.pdf", ["prevention"]),
        ("cdc-antibiotic", "Antibiotic Resistance Fact Sheet",
         "https://www.cdc.gov/antibiotic-use/community/pdfs/aaw/AU_ar_fs_508.pdf", ["prevention"]),
        ("cdc-sepsis", "Sepsis Fact Sheet",
         "https://www.cdc.gov/sepsis/pdfs/cdc_sepsis_factsheet_508.pdf", ["infectious"]),
        ("cdc-concussion", "Heads Up Concussion Fact Sheet",
         "https://www.cdc.gov/heads-up/media/pdfs/heads-up-fact-sheet-athletes.pdf", ["prevention"]),
        ("cdc-falls", "Older Adult Falls Fact Sheet",
         "https://www.cdc.gov/steadi/pdf/STEADI-FactSheet-ImportantFacts-508.pdf", ["prevention"]),
        ("cdc-pregnancy", "Pregnancy and Flu Fact Sheet",
         "https://www.cdc.gov/flu/pdf/freeresources/pregnant/flushot_pregnant_factsheet.pdf", ["influenza"]),
        ("cdc-children-flu", "Children Flu Fact Sheet",
         "https://www.cdc.gov/flu/pdf/freeresources/family/flu-guide-for-parents-2018.pdf", ["influenza"]),
    ]
    for doc_id, title, url, topics in more_cdc:
        if doc_id in existing_ok:
            continue
        candidates.append(entry(doc_id, title, url, "CDC", topics))

    # NHLBI / NIH extras + dietary guidelines + FDA
    more_nih = [
        ("nhlbi-healthy-heart", "Your Guide to a Healthy Heart",
         "https://www.nhlbi.nih.gov/files/docs/public/heart/healthy_heart.pdf", ["heart"]),
        ("nhlbi-lower-cholesterol", "Your Guide to Lowering Your Cholesterol With TLC",
         "https://www.nhlbi.nih.gov/files/docs/public/heart/chol_tlc.pdf", ["heart"]),
        ("nhlbi-live-healthier", "Your Guide to Living Well With Heart Disease",
         "https://www.nhlbi.nih.gov/files/docs/public/heart/living_well.pdf", ["heart"]),
        ("nhlbi-asthma-action", "Asthma Action Plan",
         "https://www.nhlbi.nih.gov/files/docs/public/lung/asthma_actplan.pdf", ["asthma"]),
        ("nhlbi-overweight", "Aim for a Healthy Weight",
         "https://www.nhlbi.nih.gov/files/docs/public/heart/aim_hwt.pdf", ["obesity"]),
        ("nhlbi-high-bp", "Your Guide to Lowering High Blood Pressure",
         "https://www.nhlbi.nih.gov/files/docs/public/heart/hbp_guide.pdf", ["hypertension"]),
        ("dietary-guidelines-2020", "Dietary Guidelines for Americans 2020-2025",
         "https://www.dietaryguidelines.gov/sites/default/files/2021-03/Dietary_Guidelines_for_Americans-2020-2025.pdf",
         ["nutrition"]),
        ("fda-nutrition-facts", "How to Understand and Use the Nutrition Facts Label",
         "https://www.fda.gov/media/81635/download", ["nutrition"]),
        ("fda-food-allergies", "Food Allergies: What You Need to Know",
         "https://www.fda.gov/media/122408/download", ["nutrition"]),
        ("fda-sodium", "Sodium in Your Diet",
         "https://www.fda.gov/media/84250/download", ["nutrition", "hypertension"]),
        ("fda-trans-fat", "Trans Fat",
         "https://www.fda.gov/media/129482/download", ["nutrition"]),
        ("nci-breast", "Breast Cancer Prevention Patient Version",
         "https://www.cancer.gov/publications/pdq/information-summaries/patient/breast-prevention-pdq-patient.pdf",
         ["cancer"]),
        ("nci-colon", "Colorectal Cancer Prevention Patient Version",
         "https://www.cancer.gov/publications/pdq/information-summaries/patient/colorectal-prevention-pdq-patient.pdf",
         ["cancer"]),
        ("nci-lung", "Lung Cancer Prevention Patient Version",
         "https://www.cancer.gov/publications/pdq/information-summaries/patient/lung-prevention-pdq-patient.pdf",
         ["cancer"]),
        ("nci-skin", "Skin Cancer Prevention Patient Version",
         "https://www.cancer.gov/publications/pdq/information-summaries/patient/skin-prevention-pdq-patient.pdf",
         ["cancer"]),
        ("nci-cervical", "Cervical Cancer Prevention Patient Version",
         "https://www.cancer.gov/publications/pdq/information-summaries/patient/cervical-prevention-pdq-patient.pdf",
         ["cancer"]),
        ("nci-prostate", "Prostate Cancer Prevention Patient Version",
         "https://www.cancer.gov/publications/pdq/information-summaries/patient/prostate-prevention-pdq-patient.pdf",
         ["cancer"]),
        ("samhsa-opioid", "Opioid Overdose Prevention Toolkit Facts",
         "https://store.samhsa.gov/sites/default/files/sma18-4742.pdf", ["prevention"]),
        ("samhsa-alcohol", "Tips for Teens: The Truth About Alcohol",
         "https://store.samhsa.gov/sites/default/files/pep21-03-00-001.pdf", ["prevention"]),
        ("samhsa-marijuana", "Tips for Teens: The Truth About Marijuana",
         "https://store.samhsa.gov/sites/default/files/pep21-03-00-002.pdf", ["prevention"]),
        ("ahrq-diabetes", "AHRQ Diabetes Care Quality Fact Sheet",
         "https://www.ahrq.gov/sites/default/files/wysiwyg/professionals/quality-patient-safety/quality-resources/tools/diabetes/diabetes.pdf",
         ["diabetes"]),
        ("medlineplus-guide", "MedlinePlus Guide to Healthy Web Surfing (print)",
         "https://medlineplus.gov/pdf/healthywebsurfing.pdf", ["prevention"]),
    ]
    for doc_id, title, url, topics in more_nih:
        if doc_id in existing_ok:
            continue
        candidates.append(entry(doc_id, title, url, "US Federal", topics))

    # NIDDK via Internet Archive snapshots of known good PDFs
    archive = [
        ("niddk-diarrhea", "What I need to know about Diarrhea",
         "https://web.archive.org/web/20201101000000id_/https://www.niddk.nih.gov/-/media/Files/Digestive-Diseases/wintkadiarrhea_508.pdf",
         ["digestive"]),
        ("niddk-lactose", "What I need to know about Lactose Intolerance",
         "https://web.archive.org/web/20201101000000id_/https://www.niddk.nih.gov/-/media/Files/Digestive-Diseases/lactoseintolerance_508.pdf",
         ["digestive"]),
        ("niddk-digestive-system", "The Digestive System and How It Works",
         "https://web.archive.org/web/20201101000000id_/https://www.niddk.nih.gov/-/media/Files/Digestive-Diseases/Digestive_System_508.pdf",
         ["digestive"]),
        ("niddk-kidneys-work", "Your Kidneys and How They Work",
         "https://web.archive.org/web/20191201000000id_/https://www.niddk.nih.gov/-/media/Files/Kidney-Disease/yourkidneys_508.pdf",
         ["kidney"]),
        ("niddk-uti", "Urinary Tract Infection in Adults",
         "https://web.archive.org/web/20191201000000id_/https://www.niddk.nih.gov/-/media/Files/Urologic-Diseases/uti_adults_508.pdf",
         ["urologic"]),
    ]
    for doc_id, title, url, topics in archive:
        if doc_id in existing_ok:
            continue
        candidates.append(entry(doc_id, title, url, "NIDDK/NIH (via Internet Archive)", topics))

    # Dedup
    seen: set[str] = set()
    unique: list[dict] = []
    for d in candidates:
        if d["id"] in seen:
            continue
        seen.add(d["id"])
        unique.append(d)

    print(f"Probing {len(unique)} candidate URLs…")
    verified: list[dict] = []
    headers = {
        "User-Agent": "grounded-assistant/0.1 (educational; public US.gov PDFs)",
        "Accept": "application/pdf,*/*",
    }
    with httpx.Client(timeout=30.0, headers=headers) as client:
        for d in tqdm(unique):
            # Skip probe if file already on disk
            path = PDF_DIR / d["filename"]
            if path.exists() and path.stat().st_size > 1000:
                verified.append(d)
                continue
            if probe(client, d["url"]):
                verified.append(d)

    MANIFEST.write_text(json.dumps(verified, indent=2), encoding="utf-8")
    print(f"Verified {len(verified)} PDFs → {MANIFEST}")
    if len(verified) < 100:
        print("Still under 100 — add more sources.")
        raise SystemExit(2)


if __name__ == "__main__":
    main()