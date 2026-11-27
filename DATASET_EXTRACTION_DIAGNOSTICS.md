# DATASET EXTRACTION DIAGNOSTICS

## Patient: Patient X
**Patient ID**: fad808db-bd2d-424c-a76d-e05787541fa8

### Document: Patient x\Year 1\1.png
- **Patient**: Patient X
- **Detected Document Type**: Unknown – requires review
- **Extraction Method**: ocr
- **OCR Confidence**: 64.0
- **Validation Errors**: Extraction confidence is low or the document type could not be reliably identified. Professional review recommended.

#### Raw OCR Text (Length: 941)
```
Dr: Ak MS: Reg: No: MMC 2018
hospital B/503_ 411000_ Ph: Timing: 09.00 AM - 01.00 PM, 06.00 PM - 08.00 PM Closed: Sunday
Date: 30-Aug-2023
ID: 11 - OPD6 PATIENT (M) 13Y Mob_ No:: 94 Address: Weight (Kg): 80_ Height (Cm): 200 (B.M.I: 20.00) , BP: 120/80 mmHg
Chief Complaints Clinical Findings FEVER WITH CHILLS (4 DAYS) THESE ARE TEST FINDINGS FOR TEST HEADACHE (2 DAYS) PATIENT ENTERING SAMPLE DIAGNOSIS AND SAMPLE SAMPLE PRESCRIF AUAQN Diagnosis: MALARIA
Medicine Name 1) TAB. ABCIXIMAB
Dosage Morning
Duration
8 Days (Tot:8 Tab)
2) TAB. VOMILAST
Morning, Night (After Food)
Days (Tot:16 Tab)
DOXYLAMINE IOMG PYRIDOXINE 10 MG FOLC ACID 2.5 MG
3) CAP. ZOCLAR 500
Morning
Davs (Tot:3 Cap)
CLARITHROMYCIN 50OMG
4) TAB. GESTAKIND 1O/SR
Night
Days (Tot:4 Tab)
ISOXSUPRINE 10 MG
Advice: TAKE BED REST DO NOT EAT OUTSIDE FOOD EAT EASY TO DIGEST FOOD LIKE BOILED RICE WITH DAAL
Follow Up: 04-09-2023
Susbtitute with equivalent Generics as required
```

#### Structured Extraction Output / Persisted Entities
**Timeline Event**: visit (Confidence: 74.0)
**Summary**: Dr: Ak MS: Reg: No: MMC 2018
hospital B/503_ 411000_ Ph: Timing: 09.00 AM - 01.00 PM, 06.00 PM - 08.00 PM Closed: Sunday
Date: 30-Aug-2023
ID: 11 - OPD6 PATIENT (M) 13Y Mob_ No:: 94 Address: Weight (Kg): 80_ Height (Cm): 200 (B.M.I: 20.00) 
**Medications** (0):
**Labs** (0):
**Allergies** (0):
**Diagnoses**: []


---

### Document: Patient x\Year 1\2.png
- **Patient**: Patient X
- **Detected Document Type**: Prescription
- **Extraction Method**: ocr
- **OCR Confidence**: 64.0
- **Validation Errors**: None

#### Raw OCR Text (Length: 697)
```
MBBSMD MS: Reg No: 270988 | Mob Na:
Near 411038.
"unt
LOREM IRSLS"
Timing: 09.00 AM - 02.00 PM Closed: Thursday
Date: 27-Apr-2020_ 04:37 PA
ID: 266 DEMO PATIENT (M) Address: PUNE Temp (deg): 36_ 120/80 mmHg
SAMPLE PRESCRIPTION
Medicine Name 1) TAB_ DEMO MEDICINE 1
Dosage Momino Night (Before Food) Moming Night (Before Food}
Duration
10 Days (Tot:20 Tab) Days (Tot:20 Cap) homino Eve, Night 10 Davs (After Food) (Tot:40 Tab) 1/2 Moming 1/2 Night Days [Atter Foodi (Tot:10
2) CAP: DEMO MEDICINE 2
3) TAB: DEMO MEDICINE 3
4) TAB DEMO MEDICINE 4
Advice Given: AVOID OILY AND SPICY FOOD
Follow Up: 12-05-2020
CHOICE TO PRINT CHART ON Rx
Charts
ATi
1Iir = 1 3 =
55
35 2
501%5
Squatunc MB.B.S- MD- A.s:
```

#### Structured Extraction Output / Persisted Entities
**Timeline Event**: visit (Confidence: 74.0)
**Summary**: MBBSMD MS: Reg No: 270988 | Mob Na:
Near 411038.
"unt
LOREM IRSLS"
Timing: 09.00 AM - 02.00 PM Closed: Thursday
Date: 27-Apr-2020_ 04:37 PA
ID: 266 DEMO PATIENT (M) Address: PUNE Temp (deg): 36_ 120/80 mmHg
SAMPLE PRESCRIPTION
Medicine Name
**Medications** (0):
**Labs** (0):
**Allergies** (0):
**Diagnoses**: []


---

### Document: Patient x\Year 2\1.png
- **Patient**: Patient X
- **Detected Document Type**: Prescription
- **Extraction Method**: ocr
- **OCR Confidence**: 64.0
- **Validation Errors**: None

#### Raw OCR Text (Length: 651)
```
Dc: = MBBS_MDMS Rep No: 411038. 270988 Timing: 09:00 AM 02.00 PM | LOREM IRUA Closed: Thursday
Date: 04-07-2019
ID: 14 EMO PATIENT (M) / 8 Y Address: Weight(kg): 25, Height (cms): 127, BP= 120/80 mmHg
Referred By: Dr. Demo
Diagnosis: FEVER
SAMPLE PRESCRIPTION
Medicine Name 1) TAB_ DEMO MEDICINE 1
Dosage {34+6 1 ZA {345 {a4 #nr, 1 FMT; 1 & J) 42r8.uz w I
Duration 10 [7 (3a:20 miferri) 2) CAP: DEMO MEDICINE 2 10 67 (3u:20 #4d) 3) TAB: DEMO MEDICINE 3 10 [7 (3a:40 miferri) 4) TAB: DEMO MEDICINE 4 10 67 [u1o Il@i) WITH INSTRUCTIONS IN HINDI Advice Given: Jart 531 4rm f4Q yTai vid: 15-07-2019 OREMPSUM Tcuf &loC M COES KE3E Siqntune
MB,B.S , MD M.S_
```

#### Structured Extraction Output / Persisted Entities
**Timeline Event**: visit (Confidence: 74.0)
**Summary**: Dc: = MBBS_MDMS Rep No: 411038. 270988 Timing: 09:00 AM 02.00 PM | LOREM IRUA Closed: Thursday
Date: 04-07-2019
ID: 14 EMO PATIENT (M) / 8 Y Address: Weight(kg): 25, Height (cms): 127, BP= 120/80 mmHg
Referred By: Dr. Demo
Diagnosis: FEVER

**Medications** (0):
**Labs** (0):
**Allergies** (0):
**Diagnoses**: []


---

### Document: Patient x\Year 2\2.png
- **Patient**: Patient X
- **Detected Document Type**: Prescription
- **Extraction Method**: ocr
- **OCR Confidence**: 64.0
- **Validation Errors**: None

#### Raw OCR Text (Length: 822)
```
MBBSMDMS Reg: No: 270988 Mob No:
Timing: 09.00 AM 02.00 PM Closed: Thursday
LOPEM IES4"
Date: 02-Jan-2020, 03.26 PM
ID: 14 DEMO PATIENT (M) Address: Weight(kg): 58, Height (cms): 130, BP: 120/80 mmhg
Referred By: Dr. Rane
Known History Of ABC PQR
Known History included while printing Rx
Chief Complaints ACIDITY DAyS
Clinical Findings
DEMO FINDING
Hotes; SAMPLE INTERNAL NOTE
Dlaonosis: FEVER
Detailed Prescription along with procedure conducted Complaints, Clinical Findings, DEMO PROCEDURE Diagnosis and Procedures done Medicne_ came Dosage Duration 1} TAB, DEMO MEDICINE Morning Night Days R {Betore Food) Sum (Tot:20 Tab} 2} CAP, DEMO MEDICINE cUR Hcrnino Night € $ HE? Days {Betore Fcodr TTot;20 Cap)
Investiqations: X-RAY P-53
Advice Given: AVOID OILY AND SPICY FOOD
Follow Up: 17-01-2020
Smnatuxc M.B.BS , M.D- MS_
```

#### Structured Extraction Output / Persisted Entities
**Timeline Event**: visit (Confidence: 74.0)
**Summary**: MBBSMDMS Reg: No: 270988 Mob No:
Timing: 09.00 AM 02.00 PM Closed: Thursday
LOPEM IES4"
Date: 02-Jan-2020, 03.26 PM
ID: 14 DEMO PATIENT (M) Address: Weight(kg): 58, Height (cms): 130, BP: 120/80 mmhg
Referred By: Dr. Rane
Known History Of A
**Medications** (0):
**Labs** (0):
**Allergies** (0):
**Diagnoses**: []


---

### Document: Patient x\Year 3\1.png
- **Patient**: Patient X
- **Detected Document Type**: Prescription
- **Extraction Method**: ocr
- **OCR Confidence**: 64.0
- **Validation Errors**: None

#### Raw OCR Text (Length: 802)
```
MBBS,MDMS | Reg: No: 411038. 270988 Mob: Nu: Timning: 09.00 AM 02.00 PM | LOREMIRUN Closed: Thursday
Date= 03-Oct-2019, 12:04 PM
ID: 14 _ DEMO PATIENT (M) Address: Weight(kg): 25, Height (cms): 127 (BML 15.50), BP: 120/80 mmHg
Referred By: Dr. Demo
Diagnosis: FEVER SAMPLE PRESCRIPTION WITH DATE AND TIME MedicineName Dosage  Duration 1) TAB_ DEMO MEDICINE @ontlog; @Jl0l 0IQumuo (GaHaomIn @xnnJ) (6@20@o;20 0j2l8) 2) CAP. DEMO MEDICINE @ontloe; @03l@] BIQmo (Gaumoolm @xn]) (6@20@0:20 dOnuoua) 3) TAB_ DEMO MEDICINE @onlo@l, 24@I@levv; , BIQMo 66Qalenoo- @DL0) | (0@200:40 022l8) (eaulmoolm GUbndlo_ 4) TAB DEMO MEDICINE 1/2 @Iniloel; 42 @307 @IQmuo INSTRUCTIONSINHAUAYALAM4Q42009:40 412le) Advice Given: DRINK BOILED WATER ODeMIPSUM @1Sj@10 ~Jlotojom: 18-10-2019 QCAN CoEs HERE
3mnatun
MBB.S  MD M.S.
```

#### Structured Extraction Output / Persisted Entities
**Timeline Event**: visit (Confidence: 74.0)
**Summary**: MBBS,MDMS | Reg: No: 411038. 270988 Mob: Nu: Timning: 09.00 AM 02.00 PM | LOREMIRUN Closed: Thursday
Date= 03-Oct-2019, 12:04 PM
ID: 14 _ DEMO PATIENT (M) Address: Weight(kg): 25, Height (cms): 127 (BML 15.50), BP: 120/80 mmHg
Referred By: 
**Medications** (0):
**Labs** (0):
**Allergies** (0):
**Diagnoses**: []


---

### Document: Patient x\Year 3\2.png
- **Patient**: Patient X
- **Detected Document Type**: Prescription
- **Extraction Method**: ocr
- **OCR Confidence**: 64.0
- **Validation Errors**: None

#### Raw OCR Text (Length: 615)
```
Test MBBS | Reg No: T123 Mob.Ho: 9421262709
1274
ming: 09.00 AM - 02.00 PM; 05.D0 PM - 09.00 PM Closed: Monday
Dace 05-08-2010
DUMMY PATIENT (F) Mdaresse
Reetter By: Dr.
Chlel Complaints; FEBAEB= DASI (2 DAYS)
Dlaanosis; FEVER WITH cSAMPLE PRESCRIPTION
Medicine Hati
Dosade
1) CAP. WARFARIM
Gemnto
(33*u3- (380 134' Gn
(Ley:5 5348)
FMPHETAHINE
Vaettn
DEXTROAMPHETAMINE HIXED 5lTS
(Lu:s Eutn
3) TaB_ ~ETOTTFEN
{388 ~3o , crictol) {8 ~eo)
biu
(Ley:10 rvn)
CROCNE
biu
(Ley:4 [uert} Vaettn KANMADA
5) CAP J5PIRIN
CODEINE WTHINSIEECTIONS
Adylce Given: Vy @nd OILY Food COKPLETE RED REST
Iafs Emeraa 13-08-2019 34801
MBBS
```

#### Structured Extraction Output / Persisted Entities
**Timeline Event**: visit (Confidence: 74.0)
**Summary**: Test MBBS | Reg No: T123 Mob.Ho: 9421262709
1274
ming: 09.00 AM - 02.00 PM; 05.D0 PM - 09.00 PM Closed: Monday
Dace 05-08-2010
DUMMY PATIENT (F) Mdaresse
Reetter By: Dr.
Chlel Complaints; FEBAEB= DASI (2 DAYS)
Dlaanosis; FEVER WITH cSAMPLE 
**Medications** (0):
**Labs** (0):
**Allergies** (0):
**Diagnoses**: []


---

## Patient: Patient Y
**Patient ID**: f7e49bcb-9943-4b9b-996e-11c5484a3c20

### Document: Patient y\Year 1\1.png
- **Patient**: Patient Y
- **Detected Document Type**: Unknown – requires review
- **Extraction Method**: ocr
- **OCR Confidence**: 51.5
- **Validation Errors**: Extraction confidence is low or the document type could not be reliably identified. Professional review recommended.

#### Raw OCR Text (Length: 475)
```
Dispensary Stamp
Otenarne
Addrc 
cont Hamo D4e"498 Numnby tejimcnt Ensrc dose etated
NHS Nmmbar
PRIVATE DocTOR CorcERTA XL 01DIFE)) REzETfE TArLETS 36m9 (TheTy Szx mILLIGrAm< TaKE One Tagu7 OwcE A By Zv ThE 72onING 2oz 24 (TJErTY Foun) DaYS TetaL Of 34CETY fBva) TABLETS Signature Pro cribec Date 07 /1c/aoza
doctor
ISLA
di penser
Prescm:_ Tacnt
SkyLiGHT PSYCHIATRY GROVE HOUSE,LUTYENS CLOSE LYCHPIT BASINGSTOKE HAMPSHIRE RG24 BAG UTz56 318566 HAMPSHIRE AND ISLE OF WIGHT QRL
```

#### Structured Extraction Output / Persisted Entities
**Timeline Event**: visit (Confidence: 74.0)
**Summary**: Dispensary Stamp
Otenarne
Addrc 
cont Hamo D4e"498 Numnby tejimcnt Ensrc dose etated
NHS Nmmbar
PRIVATE DocTOR CorcERTA XL 01DIFE)) REzETfE TArLETS 36m9 (TheTy Szx mILLIGrAm< TaKE One Tagu7 OwcE A By Zv ThE 72onING 2oz 24 (TJErTY Foun) DaYS
**Medications** (0):
**Labs** (0):
**Allergies** (0):
**Diagnoses**: []


---

### Document: Patient y\Year 1\2.png
- **Patient**: Patient Y
- **Detected Document Type**: Prescription
- **Extraction Method**: ocr
- **OCR Confidence**: 64.0
- **Validation Errors**: None

#### Raw OCR Text (Length: 688)
```
Quest Care Medical Clinic Anand Society, Dindayal Road, Ghatkopar Mumbai, 368585 Ph: 08097700800
questcare MEDTCA L clinic
Patient: Aakruti Kapoor Female, 31 years 8097700800 Date: 01-05-2019
Mr. Anil Kumar Sharma MD.S. (Pune) Registration No.: A-77363
Complaint: Full Body Pain, Weakness Feeling
Observations: High Body Temperature, Reddish eye
Investigations Suggested:
Cratine CBC Count
Diagnosis: Dengue
Rx
Medicine
Dosage
Duration
Measure
Instructions
Tab Rantac 150mg
1-1-1
3 days
After Meal
CAP SM FIBRO
1-0-1
5 days
C4u2ul 42
Remarks: Keep measuring body Temp. twice a day:
Next follow-up date: Friday May 03,2019 5.00 PM
Authorised Signature
This is a computer generated document
```

#### Structured Extraction Output / Persisted Entities
**Timeline Event**: visit (Confidence: 74.0)
**Summary**: Quest Care Medical Clinic Anand Society, Dindayal Road, Ghatkopar Mumbai, 368585 Ph: 08097700800
questcare MEDTCA L clinic
Patient: Aakruti Kapoor Female, 31 years 8097700800 Date: 01-05-2019
Mr. Anil Kumar Sharma MD.S. (Pune) Registration 
**Medications** (0):
**Labs** (0):
**Allergies** (0):
**Diagnoses**: []


---

### Document: Patient y\Year 2\1.jpg
- **Patient**: Patient Y
- **Detected Document Type**: Prescription
- **Extraction Method**: ocr
- **OCR Confidence**: 64.0
- **Validation Errors**: None

#### Raw OCR Text (Length: 946)
```
Clinical Prescription Pationt Name: Priyj' Sharma Age/Sex: 27 / F Weight: 60 kg Date: 01/11/2025
Dlagnosis: Jaundico (Llkely Viral Hepatitis} Investlgatlons (Il neoded): Uvei Functian Tests CBC; Viral Markers (HAY HBV, HCV} USG Abdamen
Treatment Medicinee Strength Doge Raute FreQuencyv
Duration
Uncdec cholic 300 mg n
tab PO
Twlice daily
2-4 KAbxs
Ulaanan
[D FO
gabPo
cally
7-4 4204S
COMP
Silymarin 140 mg ~yuR"]
tab PO
Iuce dally
2-4 %oe*5
Pantoprazolc Aat ttata
40mJ
tab PO
OrE daily
Lal73
paracotimo {0 Crorni
soomg
tab PO Ony #loz
Eyary ncur Asis ncedcd
Advice t0 Patlent juatuly and avatd strcruoue jctiviltez Fodow Dintnnd bolarccd dict AVDd Alcoho nnoemoko compleely_ Orink plenily Waler ard Iluikk; (ORS, coconut water) , Yatritain good personal hyg ene ventinlecillcn Auoiduah1g MhOcessan toxic mcdcations (~nalchal; acataminos Rercrt n nundico *Oreens Khar 07ayeti vortutino severe jocoMnB
Only for Educational Purposa;
Ashraful Mollah
```

#### Structured Extraction Output / Persisted Entities
**Timeline Event**: visit (Confidence: 74.0)
**Summary**: Clinical Prescription Pationt Name: Priyj' Sharma Age/Sex: 27 / F Weight: 60 kg Date: 01/11/2025
Dlagnosis: Jaundico (Llkely Viral Hepatitis} Investlgatlons (Il neoded): Uvei Functian Tests CBC; Viral Markers (HAY HBV, HCV} USG Abdamen
Trea
**Medications** (0):
**Labs** (0):
**Allergies** (0):
**Diagnoses**: []


---

### Document: Patient y\Year 2\2.jpg
- **Patient**: Patient Y
- **Detected Document Type**: Prescription
- **Extraction Method**: ocr
- **OCR Confidence**: 51.5
- **Validation Errors**: Extraction confidence is low or the document type could not be reliably identified. Professional review recommended.

#### Raw OCR Text (Length: 429)
```
Foak 1289 Nov 11
DOD PRESCRIPTION MHLLds AinlIeC ICTEM? Jehn&Deet Hm VSN
V5 5 Nerer [ergetten [Pp_Lz8 MEDCAL FAQTY DATE (DD 478) 23 Jax$9 US Never forgetten
(Superscription) Unscription) psubdna Amnphze 3944 (Subacription) Tv #JL Fveut (Sitna) Sa 5m2 U1 0 6
+10
Weor: srd LOg i+i P3e*uo6 
EPDNEE Llo? FLED BY: Jock R Frest Ipr KP UsiR 10072 Schature rank_Ahd degree ECMOH 0F | Jan 80 May Be USED   Foa S/0 0idz-LF 012-6201
MumbEr
```

#### Structured Extraction Output / Persisted Entities
**Timeline Event**: visit (Confidence: 74.0)
**Summary**: Foak 1289 Nov 11
DOD PRESCRIPTION MHLLds AinlIeC ICTEM? Jehn&Deet Hm VSN
V5 5 Nerer [ergetten [Pp_Lz8 MEDCAL FAQTY DATE (DD 478) 23 Jax$9 US Never forgetten
(Superscription) Unscription) psubdna Amnphze 3944 (Subacription) Tv #JL Fveut (Sit
**Medications** (0):
**Labs** (0):
**Allergies** (0):
**Diagnoses**: []


---

### Document: Patient y\Year 3\1.png
- **Patient**: Patient Y
- **Detected Document Type**: Prescription
- **Extraction Method**: ocr
- **OCR Confidence**: 69.5
- **Validation Errors**: None

#### Raw OCR Text (Length: 186)
```
John Smith; MD
100 South First Street Sunrise, CA (555) 654-8274 July 15, 2011 Janie Woodley
Date Patient Name: Address:
RX:
Amoxicillin teaspoon PO BID x 10 days
Refills:
John Smith) MD
```

#### Structured Extraction Output / Persisted Entities
**Timeline Event**: visit (Confidence: 74.0)
**Summary**: John Smith; MD
100 South First Street Sunrise, CA (555) 654-8274 July 15, 2011 Janie Woodley
Date Patient Name: Address:
RX:
Amoxicillin teaspoon PO BID x 10 days
Refills:
John Smith) MD
**Medications** (1):
  - Amoxicillin
**Labs** (0):
**Allergies** (0):
**Diagnoses**: []


---

### Document: Patient y\Year 3\2.jpg
- **Patient**: Patient Y
- **Detected Document Type**: Prescription
- **Extraction Method**: ocr
- **OCR Confidence**: 82.0
- **Validation Errors**: None

#### Raw OCR Text (Length: 928)
```
Dr Rakesh Kumar MBBS, MD 115,Civil Lines, Ludhiana Phone: 0161-5030987
Name: Amit Sharma Age /Sex: 55 Male Address: H. No 45, Madel Town, Ludhiana Tel: 5058677 Unit No_ C-238567 Date 07-07-2007
Tab_ Isosorbide dinitrate mg sublingually as and when required Tab_ Isosorbide mononitrate 50 mgSR lod 15 days Tab_ Atenolol 50 mg 15 days Tab_ Aspirin 100 mg 15 days
Direction: Dispense 10 tablets of isosorbide dinitrate, 15 tablets of isosorbide mononitrate, atenolol and espirin. Sig: Take these tablets after breakfast
Name: Dr Ankur Sharma, MD Regd; No 24456 (Punjab Medical Council)
Other measures: Life style change recommended Work sttess smoking, etc: Stop working and sit down at the earliest indication of pain cheit Avoid coffee _ nasal decongestant drops Atenolol contraindicated in asthmatics Do not take aspirin empty stomach Revisit after weeks or earlier in case of any distress breathlessness, fainting palpitations.
```

#### Structured Extraction Output / Persisted Entities
**Timeline Event**: visit (Confidence: 74.0)
**Summary**: Dr Rakesh Kumar MBBS, MD 115,Civil Lines, Ludhiana Phone: 0161-5030987
Name: Amit Sharma Age /Sex: 55 Male Address: H. No 45, Madel Town, Ludhiana Tel: 5058677 Unit No_ C-238567 Date 07-07-2007
Tab_ Isosorbide dinitrate mg sublingually as a
**Medications** (2):
  - Aspirin
  - Aspirin
**Labs** (0):
**Allergies** (0):
**Diagnoses**: ['Asthma']


---

### Document: Patient y\Year 3\3.jpg
- **Patient**: Patient Y
- **Detected Document Type**: Prescription
- **Extraction Method**: ocr
- **OCR Confidence**: 82.0
- **Validation Errors**: None

#### Raw OCR Text (Length: 928)
```
Dr Rakesh Kumar MBBS, MD 115,Civil Lines, Ludhiana Phone: 0161-5030987
Name: Amit Sharma Age /Sex: 55 Male Address: H. No 45, Madel Town, Ludhiana Tel: 5058677 Unit No_ C-238567 Date 07-07-2007
Tab_ Isosorbide dinitrate mg sublingually as and when required Tab_ Isosorbide mononitrate 50 mgSR lod 15 days Tab_ Atenolol 50 mg 15 days Tab_ Aspirin 100 mg 15 days
Direction: Dispense 10 tablets of isosorbide dinitrate, 15 tablets of isosorbide mononitrate, atenolol and espirin. Sig: Take these tablets after breakfast
Name: Dr Ankur Sharma, MD Regd; No 24456 (Punjab Medical Council)
Other measures: Life style change recommended Work sttess smoking, etc: Stop working and sit down at the earliest indication of pain cheit Avoid coffee _ nasal decongestant drops Atenolol contraindicated in asthmatics Do not take aspirin empty stomach Revisit after weeks or earlier in case of any distress breathlessness, fainting palpitations.
```

#### Structured Extraction Output / Persisted Entities
**Timeline Event**: visit (Confidence: 74.0)
**Summary**: Dr Rakesh Kumar MBBS, MD 115,Civil Lines, Ludhiana Phone: 0161-5030987
Name: Amit Sharma Age /Sex: 55 Male Address: H. No 45, Madel Town, Ludhiana Tel: 5058677 Unit No_ C-238567 Date 07-07-2007
Tab_ Isosorbide dinitrate mg sublingually as a
**Medications** (2):
  - Aspirin
  - Aspirin
**Labs** (0):
**Allergies** (0):
**Diagnoses**: ['Asthma']


---

### Document: Patient y\Year 3\4.jpg
- **Patient**: Patient Y
- **Detected Document Type**: Prescription
- **Extraction Method**: ocr
- **OCR Confidence**: 64.0
- **Validation Errors**: None

#### Raw OCR Text (Length: 549)
```
Dr Rakesh Kumar MBBS; MD 115, Civil Lines, Ludhiana Phone: 016[-5030987 Namc: Amit Sharma Age/Sex: 55 Male Address: H. No 445, Model tOwn, Ludhiana Tel: 5058677 Unit No C-238567 Dale 07-07-2007
Inj: Dicyclomine HCI 1O mg IM slat Tab. Dicyclomine HCI IO mg Direction: Dispense ampoule of dicyclomine and tablets of dicyclomine Sig; Take one tablet whenever needed
Name: Dr Ankur Sharma; MD Regd. No 24456 (Punjab Medical Council)
Additional measures:
Narcotics may be given Severe pain If pain due soft tissue trauma give NSAIDs Advise semisolid diet
```

#### Structured Extraction Output / Persisted Entities
**Timeline Event**: visit (Confidence: 74.0)
**Summary**: Dr Rakesh Kumar MBBS; MD 115, Civil Lines, Ludhiana Phone: 016[-5030987 Namc: Amit Sharma Age/Sex: 55 Male Address: H. No 445, Model tOwn, Ludhiana Tel: 5058677 Unit No C-238567 Dale 07-07-2007
Inj: Dicyclomine HCI 1O mg IM slat Tab. Dicycl
**Medications** (0):
**Labs** (0):
**Allergies** (0):
**Diagnoses**: []


---

### Document: Patient y\Year 3\5.jpeg
- **Patient**: Patient Y
- **Detected Document Type**: Unknown – requires review
- **Extraction Method**: ocr
- **OCR Confidence**: 51.5
- **Validation Errors**: Extraction confidence is low or the document type could not be reliably identified. Professional review recommended.

#### Raw OCR Text (Length: 273)
```
John M Brown, MD: 100 Main Street Llbertyvllle, Haryland Phone 123-4567
Name Maru Smith Address 123 Broad Street
Date Jan 9204Y
Lipitor 10 mg Tabs No. 30 Sig: tab cvery day
Refill times Label: Yes Generic if available: Yes
JM Brown MD DEA No. 1234563 State License No 65432
```

#### Structured Extraction Output / Persisted Entities
**Timeline Event**: visit (Confidence: 74.0)
**Summary**: John M Brown, MD: 100 Main Street Llbertyvllle, Haryland Phone 123-4567
Name Maru Smith Address 123 Broad Street
Date Jan 9204Y
Lipitor 10 mg Tabs No. 30 Sig: tab cvery day
Refill times Label: Yes Generic if available: Yes
JM Brown MD DEA N
**Medications** (0):
**Labs** (0):
**Allergies** (0):
**Diagnoses**: []


---

### Document: Patient y\Year 3\6.jpg
- **Patient**: Patient Y
- **Detected Document Type**: Unknown – requires review
- **Extraction Method**: ocr
- **OCR Confidence**: 51.5
- **Validation Errors**: Extraction confidence is low or the document type could not be reliably identified. Professional review recommended.

#### Raw OCR Text (Length: 200)
```
WYtt
lca Yiteda
MEDICAL CEKE NorlaGiUs4
TLAm
JeL. 544 Fl0kAC E% AN R
Dtc 02 ILZ
Befaloc Oo~ - /+45 BD Da-zsl_xil-m 10 ~a 1 4 Bp Cimet &i4e 50 ~3 +45, TD Ox?eelal SO~3 +4 QD
DSteve_Je-4soa
COAMEI EefTA
```

#### Structured Extraction Output / Persisted Entities
**Timeline Event**: visit (Confidence: 74.0)
**Summary**: WYtt
lca Yiteda
MEDICAL CEKE NorlaGiUs4
TLAm
JeL. 544 Fl0kAC E% AN R
Dtc 02 ILZ
Befaloc Oo~ - /+45 BD Da-zsl_xil-m 10 ~a 1 4 Bp Cimet &i4e 50 ~3 +45, TD Ox?eelal SO~3 +4 QD
DSteve_Je-4soa
COAMEI EefTA
**Medications** (0):
**Labs** (0):
**Allergies** (0):
**Diagnoses**: []


---
