"""Local medical knowledge: medicine normalisation mapping and drug-interaction dataset.

This is a demonstration dataset. It is extensible via configuration files and is
NOT a substitute for a professional clinical database.
"""
from __future__ import annotations

import json
from pathlib import Path

# ---------------------------------------------------------------------------
# Medicine normalisation mapping
# ---------------------------------------------------------------------------
# Each entry: normalised key -> record with generic name, brand names, active ingredient, class.
MEDICINE_MAP: dict[str, dict] = {
    "metformin": {
        "generic_name": "Metformin",
        "brand_names": ["Glucophage", "Fortamet", "Glumetza"],
        "active_ingredient": "Metformin hydrochloride",
        "drug_class": "biguanide",
    },
    "aspirin": {
        "generic_name": "Aspirin",
        "brand_names": ["Bayer", "Ecotrin"],
        "active_ingredient": "Acetylsalicylic acid",
        "drug_class": "nsaid",
    },
    "amoxicillin": {
        "generic_name": "Amoxicillin",
        "brand_names": ["Amoxil", "Moxatag"],
        "active_ingredient": "Amoxicillin",
        "drug_class": "penicillin",
    },
    "penicillin": {
        "generic_name": "Penicillin",
        "brand_names": ["Penicillin VK"],
        "active_ingredient": "Penicillin",
        "drug_class": "penicillin",
    },
    "warfarin": {
        "generic_name": "Warfarin",
        "brand_names": ["Coumadin", "Jantoven"],
        "active_ingredient": "Warfarin sodium",
        "drug_class": "anticoagulant",
    },
    "lisinopril": {
        "generic_name": "Lisinopril",
        "brand_names": ["Prinivil", "Zestril"],
        "active_ingredient": "Lisinopril",
        "drug_class": "ace_inhibitor",
    },
    "atorvastatin": {
        "generic_name": "Atorvastatin",
        "brand_names": ["Lipitor"],
        "active_ingredient": "Atorvastatin calcium",
        "drug_class": "statin",
    },
    "simvastatin": {
        "generic_name": "Simvastatin",
        "brand_names": ["Zocor"],
        "active_ingredient": "Simvastatin",
        "drug_class": "statin",
    },
    "insulin": {
        "generic_name": "Insulin",
        "brand_names": ["Humalog", "Lantus", "Novolog"],
        "active_ingredient": "Insulin",
        "drug_class": "insulin",
    },
    "paracetamol": {
        "generic_name": "Paracetamol",
        "brand_names": ["Panadol", "Tylenol"],
        "active_ingredient": "Acetaminophen",
        "drug_class": "analgesic",
    },
    "acetaminophen": {
        "generic_name": "Paracetamol",
        "brand_names": ["Tylenol", "Panadol"],
        "active_ingredient": "Acetaminophen",
        "drug_class": "analgesic",
    },
    "ibuprofen": {
        "generic_name": "Ibuprofen",
        "brand_names": ["Advil", "Motrin"],
        "active_ingredient": "Ibuprofen",
        "drug_class": "nsaid",
    },
    "naproxen": {
        "generic_name": "Naproxen",
        "brand_names": ["Aleve"],
        "active_ingredient": "Naproxen",
        "drug_class": "nsaid",
    },
    "clopidogrel": {
        "generic_name": "Clopidogrel",
        "brand_names": ["Plavix"],
        "active_ingredient": "Clopidogrel",
        "drug_class": "antiplatelet",
    },
    "omeprazole": {
        "generic_name": "Omeprazole",
        "brand_names": ["Prilosec", "Losec"],
        "active_ingredient": "Omeprazole",
        "drug_class": "ppi",
    },
    "losartan": {
        "generic_name": "Losartan",
        "brand_names": ["Cozaar"],
        "active_ingredient": "Losartan potassium",
        "drug_class": "arb",
    },
    "amlodipine": {
        "generic_name": "Amlodipine",
        "brand_names": ["Norvasc"],
        "active_ingredient": "Amlodipine besylate",
        "drug_class": "calcium_channel_blocker",
    },
    "hydrochlorothiazide": {
        "generic_name": "Hydrochlorothiazide",
        "brand_names": ["Microzide", "Hydrodiuril"],
        "active_ingredient": "Hydrochlorothiazide",
        "drug_class": "thiazide_diuretic",
    },
    "levothyroxine": {
        "generic_name": "Levothyroxine",
        "brand_names": ["Synthroid", "Levoxyl"],
        "active_ingredient": "Levothyroxine",
        "drug_class": "thyroid_hormone",
    },
    "sertraline": {
        "generic_name": "Sertraline",
        "brand_names": ["Zoloft"],
        "active_ingredient": "Sertraline hydrochloride",
        "drug_class": "ssri",
    },
    "ciprofloxacin": {
        "generic_name": "Ciprofloxacin",
        "brand_names": ["Cipro"],
        "active_ingredient": "Ciprofloxacin",
        "drug_class": "fluoroquinolone",
    },
    "doxycycline": {
        "generic_name": "Doxycycline",
        "brand_names": ["Vibramycin"],
        "active_ingredient": "Doxycycline",
        "drug_class": "tetracycline",
    },
    "azithromycin": {
        "generic_name": "Azithromycin",
        "brand_names": ["Zithromax", "Z-Pak"],
        "active_ingredient": "Azithromycin",
        "drug_class": "macrolide",
    },
    "prednisone": {
        "generic_name": "Prednisone",
        "brand_names": ["Deltasone", "Rayos"],
        "active_ingredient": "Prednisone",
        "drug_class": "corticosteroid",
    },
    "gabapentin": {
        "generic_name": "Gabapentin",
        "brand_names": ["Neurontin"],
        "active_ingredient": "Gabapentin",
        "drug_class": "anticonvulsant",
    },
    "tramadol": {
        "generic_name": "Tramadol",
        "brand_names": ["Ultram"],
        "active_ingredient": "Tramadol",
        "drug_class": "opioid",
    },
    "codeine": {
        "generic_name": "Codeine",
        "brand_names": ["Tylenol with Codeine"],
        "active_ingredient": "Codeine",
        "drug_class": "opioid",
    },
    "digoxin": {
        "generic_name": "Digoxin",
        "brand_names": ["Lanoxin"],
        "active_ingredient": "Digoxin",
        "drug_class": "cardiac_glycoside",
    },
    "furosemide": {
        "generic_name": "Furosemide",
        "brand_names": ["Lasix"],
        "active_ingredient": "Furosemide",
        "drug_class": "loop_diuretic",
    },
    "metoprolol": {
        "generic_name": "Metoprolol",
        "brand_names": ["Lopressor", "Toprol-XL"],
        "active_ingredient": "Metoprolol tartrate",
        "drug_class": "beta_blocker",
    },
    "amiodarone": {
        "generic_name": "Amiodarone",
        "brand_names": ["Cordarone", "Pacerone"],
        "active_ingredient": "Amiodarone hydrochloride",
        "drug_class": "antiarrhythmic",
    },
    "potassium": {
        "generic_name": "Potassium Chloride",
        "brand_names": ["K-Dur", "Klor-Con", "Potassium"],
        "active_ingredient": "Potassium chloride",
        "drug_class": "potassium_supplement",
    },
    "spironolactone": {
        "generic_name": "Spironolactone",
        "brand_names": ["Aldactone"],
        "active_ingredient": "Spironolactone",
        "drug_class": "potassium_sparing_diuretic",
    },
    "enalapril": {
        "generic_name": "Enalapril",
        "brand_names": ["Vasotec"],
        "active_ingredient": "Enalapril maleate",
        "drug_class": "ace_inhibitor",
    },
    "ketorolac": {
        "generic_name": "Ketorolac",
        "brand_names": ["Toradol"],
        "active_ingredient": "Ketorolac tromethamine",
        "drug_class": "nsaid",
    },
    "apixaban": {
        "generic_name": "Apixaban",
        "brand_names": ["Eliquis"],
        "active_ingredient": "Apixaban",
        "drug_class": "anticoagulant",
    },
    "gemfibrozil": {
        "generic_name": "Gemfibrozil",
        "brand_names": ["Lopid"],
        "active_ingredient": "Gemfibrozil",
        "drug_class": "fibrate",
    },
    "clarithromycin": {
        "generic_name": "Clarithromycin",
        "brand_names": ["Biaxin"],
        "active_ingredient": "Clarithromycin",
        "drug_class": "macrolide",
    },
    "fluoxetine": {
        "generic_name": "Fluoxetine",
        "brand_names": ["Prozac"],
        "active_ingredient": "Fluoxetine hydrochloride",
        "drug_class": "ssri",
    },
    "verapamil": {
        "generic_name": "Verapamil",
        "brand_names": ["Calan", "Isoptin"],
        "active_ingredient": "Verapamil hydrochloride",
        "drug_class": "non_dhp_ccb",
    },
    "diltiazem": {
        "generic_name": "Diltiazem",
        "brand_names": ["Cardizem"],
        "active_ingredient": "Diltiazem hydrochloride",
        "drug_class": "non_dhp_ccb",
    },
    "methotrexate": {
        "generic_name": "Methotrexate",
        "brand_names": ["Trexall", "Otrexup"],
        "active_ingredient": "Methotrexate",
        "drug_class": "antimetabolite",
    },
    "ampicillin": {
        "generic_name": "Ampicillin",
        "brand_names": ["Principen"],
        "active_ingredient": "Ampicillin",
        "drug_class": "penicillin",
    },
    "piperacillin": {
        "generic_name": "Piperacillin",
        "brand_names": ["Zosyn"],
        "active_ingredient": "Piperacillin",
        "drug_class": "penicillin",
    },
    "cephalexin": {
        "generic_name": "Cephalexin",
        "brand_names": ["Keflex"],
        "active_ingredient": "Cephalexin",
        "drug_class": "cephalosporin_1st",
    },
    "sulfamethoxazole": {
        "generic_name": "Sulfamethoxazole",
        "brand_names": ["Bactrim", "Septra", "Cotrimoxazole"],
        "active_ingredient": "Sulfamethoxazole",
        "drug_class": "sulfonamide",
    },
    "levofloxacin": {
        "generic_name": "Levofloxacin",
        "brand_names": ["Levaquin"],
        "active_ingredient": "Levofloxacin",
        "drug_class": "fluoroquinolone",
    },
    "dexamethasone": {
        "generic_name": "Dexamethasone",
        "brand_names": ["Decadron"],
        "active_ingredient": "Dexamethasone",
        "drug_class": "corticosteroid",
    },
    "phenelzine": {
        "generic_name": "Phenelzine",
        "brand_names": ["Nardil"],
        "active_ingredient": "Phenelzine sulfate",
        "drug_class": "maoi",
    },
    "linezolid": {
        "generic_name": "Linezolid",
        "brand_names": ["Zyvox"],
        "active_ingredient": "Linezolid",
        "drug_class": "maoi",
    },
    "lithium": {
        "generic_name": "Lithium",
        "brand_names": ["Lithobid", "Eskalith"],
        "active_ingredient": "Lithium carbonate",
        "drug_class": "mood_stabilizer",
    },
    "iodinated_contrast": {
        "generic_name": "Iodinated Contrast",
        "brand_names": ["Iohexol", "Omnipaque", "Iopamidol", "Radiocontrast", "Contrast Media"],
        "active_ingredient": "Iodinated radiocontrast media",
        "drug_class": "radiocontrast",
    },
    "atenolol": {
        "generic_name": "Atenolol",
        "brand_names": ["Tenormin"],
        "active_ingredient": "Atenolol",
        "drug_class": "beta_blocker",
    },
    "rivaroxaban": {
        "generic_name": "Rivaroxaban",
        "brand_names": ["Xarelto"],
        "active_ingredient": "Rivaroxaban",
        "drug_class": "anticoagulant",
    },
    "erythromycin": {
        "generic_name": "Erythromycin",
        "brand_names": ["Ery-Tab"],
        "active_ingredient": "Erythromycin",
        "drug_class": "macrolide",
    },
    "fenofibrate": {
        "generic_name": "Fenofibrate",
        "brand_names": ["Tricor"],
        "active_ingredient": "Fenofibrate",
        "drug_class": "fibrate",
    },
    "citalopram": {
        "generic_name": "Citalopram",
        "brand_names": ["Celexa"],
        "active_ingredient": "Citalopram hydrobromide",
        "drug_class": "ssri",
    },
}

# Cross-reactive allergy classes (allergy drug class -> related medication drug classes)
ALLERGY_CROSS_REACTIVITY: dict[str, set[str]] = {
    "penicillin": {"penicillin", "cephalosporin_1st"},
    "cephalosporin_1st": {"cephalosporin_1st", "penicillin"},
    "nsaid": {"nsaid"},
    "sulfonamide": {"sulfonamide"},
}

# ---------------------------------------------------------------------------
# Drug interaction dataset (demonstration)
# ---------------------------------------------------------------------------
# Each entry: pair of two normalised keys -> description + risk level.
DRUG_INTERACTIONS: dict[tuple[str, str], dict] = {
    ("warfarin", "aspirin"): {
        "risk": "High",
        "description": "Both warfarin and aspirin affect blood clotting. Combined use may increase the risk of bleeding.",
    },
    ("warfarin", "ibuprofen"): {
        "risk": "High",
        "description": "NSAIDs such as ibuprofen can increase bleeding risk when taken with warfarin.",
    },
    ("warfarin", "naproxen"): {
        "risk": "High",
        "description": "NSAIDs such as naproxen can increase bleeding risk when taken with warfarin.",
    },
    ("warfarin", "ketorolac"): {
        "risk": "Critical",
        "description": "Ketorolac with warfarin carries a severe risk of major gastrointestinal bleeding.",
    },
    ("warfarin", "clopidogrel"): {
        "risk": "High",
        "description": "Combining warfarin with clopidogrel may significantly increase bleeding risk.",
    },
    ("warfarin", "ciprofloxacin"): {
        "risk": "High",
        "description": "Ciprofloxacin may potentiate warfarin anticoagulation and raise INR/bleeding risk.",
    },
    ("apixaban", "ibuprofen"): {
        "risk": "High",
        "description": "NSAIDs such as ibuprofen increase bleeding risk when combined with apixaban.",
    },
    ("apixaban", "naproxen"): {
        "risk": "High",
        "description": "NSAIDs such as naproxen increase bleeding risk when combined with apixaban.",
    },
    ("apixaban", "aspirin"): {
        "risk": "High",
        "description": "Combining apixaban with aspirin increases the risk of major bleeding.",
    },
    ("aspirin", "clopidogrel"): {
        "risk": "High",
        "description": "Combined antiplatelet therapy with aspirin and clopidogrel increases bleeding risk.",
    },
    ("simvastatin", "amiodarone"): {
        "risk": "High",
        "description": "Simvastatin combined with amiodarone raises the risk of muscle toxicity (rhabdomyolysis).",
    },
    ("simvastatin", "gemfibrozil"): {
        "risk": "High",
        "description": "Combining simvastatin with gemfibrozil significantly elevates rhabdomyolysis risk.",
    },
    ("atorvastatin", "gemfibrozil"): {
        "risk": "High",
        "description": "Combining atorvastatin with gemfibrozil increases myopathy and rhabdomyolysis risk.",
    },
    ("simvastatin", "clarithromycin"): {
        "risk": "High",
        "description": "Clarithromycin strongly inhibits simvastatin metabolism, increasing rhabdomyolysis risk.",
    },
    ("atorvastatin", "clarithromycin"): {
        "risk": "High",
        "description": "Clarithromycin inhibits atorvastatin metabolism, increasing muscle toxicity risk.",
    },
    ("atorvastatin", "ciprofloxacin"): {
        "risk": "Medium",
        "description": "Ciprofloxacin may slightly increase statin exposure and muscle toxicity risk.",
    },
    ("lisinopril", "losartan"): {
        "risk": "High",
        "description": "Combining ACE inhibitors with ARBs is generally avoided due to risk of kidney injury and hyperkalaemia.",
    },
    ("enalapril", "losartan"): {
        "risk": "High",
        "description": "Combining ACE inhibitors with ARBs increases risk of renal impairment and hyperkalaemia.",
    },
    ("lisinopril", "spironolactone"): {
        "risk": "High",
        "description": "ACE inhibitors with potassium-sparing diuretics can cause severe hyperkalaemia.",
    },
    ("enalapril", "spironolactone"): {
        "risk": "High",
        "description": "ACE inhibitors with potassium-sparing diuretics can cause severe hyperkalaemia.",
    },
    ("losartan", "spironolactone"): {
        "risk": "High",
        "description": "ARBs with potassium-sparing diuretics can cause severe hyperkalaemia.",
    },
    ("potassium", "lisinopril"): {
        "risk": "High",
        "description": "Potassium supplements with ACE inhibitors may cause severe hyperkalaemia.",
    },
    ("potassium", "losartan"): {
        "risk": "High",
        "description": "Potassium supplements with ARBs may cause severe hyperkalaemia.",
    },
    ("potassium", "spironolactone"): {
        "risk": "High",
        "description": "Potassium supplements with spironolactone carry a high risk of severe hyperkalaemia.",
    },
    ("tramadol", "sertraline"): {
        "risk": "High",
        "description": "Combining tramadol with SSRIs may increase the risk of serotonin syndrome and seizures.",
    },
    ("tramadol", "fluoxetine"): {
        "risk": "High",
        "description": "Combining tramadol with fluoxetine increases serotonin syndrome risk and alters tramadol efficacy.",
    },
    ("tramadol", "codeine"): {
        "risk": "Medium",
        "description": "Combining multiple opioids may increase sedation and respiratory depression risk.",
    },
    ("metoprolol", "verapamil"): {
        "risk": "High",
        "description": "Beta-blockers with verapamil carry a high risk of severe bradycardia and heart block.",
    },
    ("metoprolol", "diltiazem"): {
        "risk": "High",
        "description": "Beta-blockers with diltiazem carry a risk of bradycardia and AV conduction block.",
    },
    ("methotrexate", "ibuprofen"): {
        "risk": "High",
        "description": "NSAIDs reduce renal clearance of methotrexate, increasing risk of severe methotrexate toxicity.",
    },
    ("methotrexate", "naproxen"): {
        "risk": "High",
        "description": "NSAIDs reduce renal clearance of methotrexate, increasing risk of severe methotrexate toxicity.",
    },
    ("methotrexate", "amoxicillin"): {
        "risk": "High",
        "description": "Penicillins may decrease methotrexate excretion, raising the risk of methotrexate toxicity.",
    },
    ("ciprofloxacin", "prednisone"): {
        "risk": "Medium",
        "description": "Fluoroquinolones combined with corticosteroids increase the risk of tendinitis and tendon rupture.",
    },
    ("levofloxacin", "prednisone"): {
        "risk": "Medium",
        "description": "Fluoroquinolones combined with corticosteroids increase the risk of tendinitis and tendon rupture.",
    },
    ("ciprofloxacin", "dexamethasone"): {
        "risk": "Medium",
        "description": "Fluoroquinolones combined with corticosteroids increase the risk of tendon rupture.",
    },
    ("metformin", "furosemide"): {
        "risk": "Medium",
        "description": "Loop diuretics may affect kidney function and lactic acidosis risk with metformin.",
    },
    ("digoxin", "furosemide"): {
        "risk": "High",
        "description": "Diuretic-induced potassium loss may increase digoxin toxicity risk.",
    },
    ("aspirin", "ibuprofen"): {
        "risk": "Medium",
        "description": "Combining NSAIDs may increase gastrointestinal bleeding risk; ibuprofen may reduce aspirin's antiplatelet effect.",
    },
    ("metformin", "iodinated_contrast"): {
        "risk": "High",
        "description": "Iodinated radiocontrast media can impair renal clearance of metformin, raising the risk of lactic acidosis.",
    },
    ("sertraline", "phenelzine"): {
        "risk": "Critical",
        "description": "SSRIs combined with MAOIs carry a life-threatening risk of serotonin syndrome.",
    },
    ("fluoxetine", "phenelzine"): {
        "risk": "Critical",
        "description": "SSRIs combined with MAOIs carry a life-threatening risk of serotonin syndrome.",
    },
    ("sertraline", "linezolid"): {
        "risk": "Critical",
        "description": "Linezolid has MAOI activity; combining with sertraline carries severe serotonin syndrome risk.",
    },
    ("fluoxetine", "linezolid"): {
        "risk": "Critical",
        "description": "Linezolid has MAOI activity; combining with fluoxetine carries severe serotonin syndrome risk.",
    },
    ("citalopram", "amiodarone"): {
        "risk": "High",
        "description": "Both citalopram and amiodarone prolong the QT interval, increasing torsades de pointes risk.",
    },
    ("citalopram", "azithromycin"): {
        "risk": "Medium",
        "description": "Combined QT-prolonging agents increase the risk of ventricular arrhythmias.",
    },
    ("citalopram", "tramadol"): {
        "risk": "High",
        "description": "Combining citalopram with tramadol increases serotonin syndrome and seizure risk.",
    },
    ("rivaroxaban", "ibuprofen"): {
        "risk": "High",
        "description": "NSAIDs increase bleeding risk when combined with rivaroxaban.",
    },
    ("rivaroxaban", "naproxen"): {
        "risk": "High",
        "description": "NSAIDs increase bleeding risk when combined with rivaroxaban.",
    },
    ("rivaroxaban", "aspirin"): {
        "risk": "High",
        "description": "Combining rivaroxaban with aspirin increases risk of major hemorrhage.",
    },
    ("warfarin", "azithromycin"): {
        "risk": "High",
        "description": "Macrolide antibiotics may increase warfarin levels and INR, elevating bleeding risk.",
    },
    ("warfarin", "clarithromycin"): {
        "risk": "High",
        "description": "Clarithromycin inhibits warfarin metabolism, markedly increasing bleeding risk.",
    },
    ("warfarin", "amiodarone"): {
        "risk": "Critical",
        "description": "Amiodarone strongly potentiates warfarin anticoagulation and carries severe bleeding risk.",
    },
    ("warfarin", "fluoxetine"): {
        "risk": "Medium",
        "description": "SSRIs inhibit platelet function and may elevate bleeding risk with warfarin.",
    },
    ("digoxin", "amiodarone"): {
        "risk": "High",
        "description": "Amiodarone significantly increases serum digoxin concentrations and toxicity risk.",
    },
    ("digoxin", "clarithromycin"): {
        "risk": "High",
        "description": "Clarithromycin increases digoxin bioavailability and risk of digoxin toxicity.",
    },
    ("digoxin", "verapamil"): {
        "risk": "High",
        "description": "Verapamil increases serum digoxin levels and compounds AV nodal conduction slowing.",
    },
    ("atenolol", "verapamil"): {
        "risk": "High",
        "description": "Beta-blockers with verapamil carry high risk of severe bradycardia and AV block.",
    },
    ("atenolol", "diltiazem"): {
        "risk": "High",
        "description": "Beta-blockers with diltiazem carry risk of severe bradycardia and heart block.",
    },
    ("lithium", "ibuprofen"): {
        "risk": "High",
        "description": "NSAIDs decrease renal lithium clearance and can precipitate lithium toxicity.",
    },
    ("lithium", "naproxen"): {
        "risk": "High",
        "description": "NSAIDs decrease renal lithium clearance and can precipitate lithium toxicity.",
    },
    ("lithium", "lisinopril"): {
        "risk": "High",
        "description": "ACE inhibitors can increase serum lithium concentrations and cause toxicity.",
    },
    ("lithium", "hydrochlorothiazide"): {
        "risk": "High",
        "description": "Thiazide diuretics reduce lithium excretion and significantly elevate toxicity risk.",
    },
    ("clopidogrel", "omeprazole"): {
        "risk": "High",
        "description": "Omeprazole inhibits CYP2C19 activation of clopidogrel, reducing its antiplatelet efficacy.",
    },
    ("simvastatin", "erythromycin"): {
        "risk": "High",
        "description": "Erythromycin strongly inhibits CYP3A4 metabolism of simvastatin, raising rhabdomyolysis risk.",
    },
    ("simvastatin", "diltiazem"): {
        "risk": "Medium",
        "description": "Diltiazem increases simvastatin exposure and risk of myopathy.",
    },
    ("atorvastatin", "fenofibrate"): {
        "risk": "Medium",
        "description": "Combined statin and fibrate therapy increases risk of myopathy.",
    },
    ("methotrexate", "piperacillin"): {
        "risk": "High",
        "description": "Penicillins reduce renal elimination of methotrexate, increasing severe toxicity risk.",
    },
    ("methotrexate", "sulfamethoxazole"): {
        "risk": "Critical",
        "description": "Sulfonamides compound folate antagonism and reduce methotrexate clearance, risking fatal pancytopenia.",
    },
}

RULE_ENGINE_VERSION = "2.0"


def _load_extension_json() -> tuple[dict, dict]:
    """Optionally load extension mappings from a JSON file if present."""
    base = Path(__file__).resolve().parent / "extensions"
    meds = {}
    interactions = {}
    if base.exists():
        for f in base.glob("*.json"):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                meds.update(data.get("medicines", {}))
                for pair, info in data.get("interactions", {}).items():
                    a, b = pair.lower().split("_")
                    interactions[(a, b)] = info
            except Exception:  # pragma: no cover
                continue
    return meds, interactions


_MED_EXT, _INT_EXT = _load_extension_json()
if _MED_EXT:
    MEDICINE_MAP.update(_MED_EXT)
if _INT_EXT:
    DRUG_INTERACTIONS.update(_INT_EXT)


def get_interaction(a: str, b: str) -> dict | None:
    """Look up an interaction between two normalised medicine keys."""
    key = frozenset((a, b))
    for (x, y), info in DRUG_INTERACTIONS.items():
        if frozenset((x, y)) == key:
            return info
    return None
