import os
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from werkzeug.utils import secure_filename
from ocr_engine import process_document
from rag_engine import initialize_rag, chat_with_rag

app = Flask(__name__, static_folder='../frontend', static_url_path='/')
CORS(app)

UPLOAD_FOLDER = 'uploads'
OUTPUT_FOLDER = '../uploaded files'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Global variable to hold RAG components
rag_system = None

@app.route('/')
def index():
    return send_from_directory(app.static_folder, 'index.html')

@app.route('/upload', methods=['POST'])
def upload_file():
    global rag_system
    
    if 'files' not in request.files:
        return jsonify({'error': 'No files part'}), 400
        
    files = request.files.getlist('files')
    doc_type = request.form.get('doc_type', 'auto')
    
    if not files or files[0].filename == '':
        return jsonify({'error': 'No selected files'}), 400

    processed_texts = []
    saved_files = []
    
    for file in files:
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        saved_files.append(filepath)
        
        try:
            # Process the document and get extracted text
            text, docx_path = process_document(filepath, doc_type, OUTPUT_FOLDER)
            processed_texts.append(text)
        except Exception as e:
            return jsonify({'error': f'Error processing {filename}: {str(e)}'}), 500
            
    # Combine all extracted texts and initialize RAG
    combined_text = "\n\n".join(processed_texts)
    
    if not combined_text.strip():
        return jsonify({'error': 'No text could be extracted from the documents.'}), 400
        
    try:
        rag_system = initialize_rag(combined_text)
    except Exception as e:
        return jsonify({'error': f'Error initializing RAG: {str(e)}'}), 500

    return jsonify({
        'message': f'Successfully processed {len(files)} files',
        'files_saved': len(saved_files)
    }), 200

@app.route('/chat', methods=['POST'])
def chat():
    global rag_system
    
    if not rag_system:
        return jsonify({'error': 'No documents uploaded yet. Please upload documents first.'}), 400
        
    data = request.get_json()
    message = data.get('message', '')
    
    if not message:
        return jsonify({'error': 'Message is required'}), 400
        
    try:
        response = chat_with_rag(rag_system, message)
        return jsonify({'response': response}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)
