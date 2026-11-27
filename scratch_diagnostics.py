import json
import os

def main():
    json_path = 'ygc_dataset_validation.json'
    base_dataset_path = r'dataset-validation-input\DataSet YGC26'

    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    report_lines = ["# DATASET EXTRACTION DIAGNOSTICS\n"]

    for patient_name, patient_data in data['patients'].items():
        report_lines.append(f"## Patient: {patient_name}")
        report_lines.append(f"**Patient ID**: {patient_data['id']}\n")

        for doc in patient_data['documents']:
            doc_info = doc['document']
            job = doc['job']
            pages = doc.get('pages', [])
            
            orig_name = doc_info['original_name']
            dataset_path = doc.get('dataset_path', '')
            full_img_path = os.path.join(base_dataset_path, dataset_path)
            
            doc_id = doc_info['id']
            
            # Find timeline event for this doc
            timeline_events = [t for t in patient_data.get('timeline', []) if t.get('source_document_id') == doc_id]
            
            raw_ocr_text = "\n".join([p['text'] for p in pages])
            ocr_text_length = len(raw_ocr_text)
            
            report_lines.append(f"### Document: {dataset_path}")
            report_lines.append(f"- **Patient**: {patient_name}")
            report_lines.append(f"- **Detected Document Type**: {doc_info['classification']}")
            report_lines.append(f"- **Extraction Method**: {doc_info['text_extraction_method']}")
            report_lines.append(f"- **OCR Confidence**: {doc_info['overall_confidence']}")
            report_lines.append(f"- **Validation Errors**: {job.get('error_message') or 'None'}")
            
            report_lines.append(f"\n#### Raw OCR Text (Length: {ocr_text_length})\n```\n{raw_ocr_text}\n```\n")
            
            report_lines.append(f"#### Structured Extraction Output / Persisted Entities")
            if not timeline_events:
                report_lines.append("No timeline events found for this document.\n")
            
            for t in timeline_events:
                report_lines.append(f"**Timeline Event**: {t.get('event_type')} (Confidence: {t.get('confidence')})")
                report_lines.append(f"**Summary**: {t.get('summary')}")
                
                meds = t.get('medications', [])
                report_lines.append(f"**Medications** ({len(meds)}):")
                for m in meds:
                    report_lines.append(f"  - {m}")
                
                labs = t.get('lab_results', [])
                report_lines.append(f"**Labs** ({len(labs)}):")
                for l in labs:
                    report_lines.append(f"  - {l}")
                    
                allergies = t.get('allergies', [])
                report_lines.append(f"**Allergies** ({len(allergies)}):")
                for a in allergies:
                    report_lines.append(f"  - {a}")
                    
                report_lines.append(f"**Diagnoses**: {t.get('diagnoses')}")
                report_lines.append("\n")
                
            report_lines.append("---\n")

    with open('DATASET_EXTRACTION_DIAGNOSTICS.md', 'w', encoding='utf-8') as f:
        f.write("\n".join(report_lines))

if __name__ == '__main__':
    main()
