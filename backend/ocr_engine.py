import os
import fitz  # PyMuPDF
from PIL import Image
import io
from docx import Document

# Lazy loaded models
paddle_ocr_model = None
trocr_processor = None
trocr_model = None

def get_paddle_ocr():
    global paddle_ocr_model
    if paddle_ocr_model is None:
        print("Loading PaddleOCR...")
        from paddleocr import PaddleOCR
        paddle_ocr_model = PaddleOCR(use_angle_cls=True, lang='en')
    return paddle_ocr_model

def get_trocr():
    global trocr_processor, trocr_model
    if trocr_processor is None or trocr_model is None:
        print("Loading TrOCR...")
        from transformers import TrOCRProcessor, VisionEncoderDecoderModel
        processor_name = "microsoft/trocr-base-handwritten"
        trocr_processor = TrOCRProcessor.from_pretrained(processor_name)
        trocr_model = VisionEncoderDecoderModel.from_pretrained(processor_name)
    return trocr_processor, trocr_model

def extract_typed_pdf(filepath):
    print("Extracting Typed PDF using PyMuPDF...")
    text = ""
    try:
        doc = fitz.open(filepath)
        for page in doc:
            text += page.get_text()
        doc.close()
    except Exception as e:
        print(f"Error in PyMuPDF: {e}")
    return text

def extract_scanned_pdf(filepath):
    print("Extracting Scanned PDF using PaddleOCR...")
    text = ""
    try:
        ocr = get_paddle_ocr()
        if filepath.lower().endswith('.pdf'):
            doc = fitz.open(filepath)
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                pix = page.get_pixmap(alpha=False)
                img_path = f"{filepath}_page_{page_num}.png"
                pix.save(img_path)
                
                # In PaddleOCR 3.5, the cls argument might be removed or it uses predict
                # We'll just call it without cls=True
                try:
                    result = ocr.ocr(img_path)
                except Exception:
                    result = ocr.predict(img_path)
                    
                if result and isinstance(result, list) and result[0]:
                    for line in result[0]:
                        if isinstance(line, list) and len(line) > 1 and isinstance(line[1], tuple):
                            text += line[1][0] + "\n"
                        
                os.remove(img_path)
            doc.close()
        else:
            # It's an image
            try:
                result = ocr.ocr(filepath)
            except Exception:
                result = ocr.predict(filepath)
                
            if result and isinstance(result, list) and result[0]:
                for line in result[0]:
                    if isinstance(line, list) and len(line) > 1 and isinstance(line[1], tuple):
                        text += line[1][0] + "\n"
    except Exception as e:
        print(f"Error in PaddleOCR: {e}. Falling back to TrOCR...")
    
    if not text.strip():
        print("PaddleOCR returned empty text, falling back to TrOCR...")
        text = extract_handwritten(filepath)
        
    return text

def extract_handwritten(filepath):
    print("Extracting Handwritten Document using TrOCR...")
    processor, model = get_trocr()
    text = ""
    try:
        images = []
        if filepath.lower().endswith('.pdf'):
            doc = fitz.open(filepath)
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                pix = page.get_pixmap(alpha=False)
                img_data = pix.tobytes("png")
                image = Image.open(io.BytesIO(img_data)).convert("RGB")
                images.append(image)
            doc.close()
        else:
            images.append(Image.open(filepath).convert("RGB"))
            
        for img in images:
            # TrOCR can be sensitive to image size/resolution, might need chunks but we do full image for simplicity here
            pixel_values = processor(images=img, return_tensors="pt").pixel_values
            generated_ids = model.generate(pixel_values)
            generated_text = processor.batch_decode(generated_ids, skip_special_tokens=True)[0]
            text += generated_text + "\n"
            
    except Exception as e:
        print(f"Error in TrOCR: {e}")
    return text

def save_to_docx(text, output_path):
    doc = Document()
    doc.add_heading('Extracted Document Text', 0)
    doc.add_paragraph(text)
    doc.save(output_path)
    print(f"Saved extracted text to {output_path}")

def process_document(filepath, doc_type, output_folder):
    """
    Processes the document based on type, extracts text, saves to docx, and returns text.
    """
    text = ""
    filename = os.path.basename(filepath)
    name, ext = os.path.splitext(filename)
    
    # Simple heuristic if doc_type is auto
    if doc_type == 'auto':
        if ext.lower() in ['.png', '.jpg', '.jpeg']:
            # Assume scanned image for now if not specified
            doc_type = 'scanned'
        else:
            # Try typed first
            text = extract_typed_pdf(filepath)
            if len(text.strip()) > 50:
                doc_type = 'typed'
            else:
                # Fallback to scanned if PyMuPDF finds little/no text
                print("Minimal text found by PyMuPDF, falling back to PaddleOCR...")
                doc_type = 'scanned'
                text = "" # reset

    if doc_type == 'typed' and not text:
        text = extract_typed_pdf(filepath)
    elif doc_type == 'scanned':
        text = extract_scanned_pdf(filepath)
    elif doc_type == 'handwritten':
        text = extract_handwritten(filepath)
        
    # Optional: We could use Ollama to clean up the OCR text here if needed.
    
    # Save to Word Document
    docx_filename = f"{name}_extracted.docx"
    docx_path = os.path.join(output_folder, docx_filename)
    save_to_docx(text, docx_path)
    
    return text, docx_path
