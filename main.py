from flask import Flask
import os
import io
import pickle
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload, MediaFileUpload
from google.auth.transport.requests import Request
from PyPDF2 import PdfMerger

# --- Flask App für Cloud Run ---
app = Flask(_name_)

# --- Google Drive Ordner-IDs ---
FOLDER_IDS = {
    "LIEFERSCHEIN": "1lt-RvOLasPAo7eFAond6sFNuUAARLNVd",
    "LIEFERSCHEIN_ARCHIV_1": "13A_Pg27Va_x1e-3gVFUzXuDr1LhVHEgc",
    "LIEFERSCHEIN_ARCHIV_2": "1mhLMgsBNv4q6OO1AWq3sZBiKkKlCc_DV",
    "ETIKETTEN": "14UWRRrHD0uGIpR71WkXb7Rqq5JyIGAia",
    "ETIKETTEN_ARCHIV_1": "1AKRaS944FkmP4VKbTsInLXIp_hRLO6VH",
    "ETIKETTEN_ARCHIV_2": "16qeoKAkHG2PEgdTJVNFmrugIqFxMOiw1"
}

# --- Verbindung zu Google Drive herstellen ---
def get_drive_service():
    if not os.path.exists("token.pkl"):
        raise Exception("❌ token.pkl nicht gefunden!")
    with open("token.pkl", "rb") as token:
        creds = pickle.load(token)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("drive", "v3", credentials=creds)

# --- PDF-Dateien aus einem Ordner auflisten ---
def list_pdfs(service, folder_id):
    results = service.files().list(
        q=f"'{folder_id}' in parents and mimeType='application/pdf' and trashed=false",
        fields="files(id, name)"
    ).execute()
    return results.get("files", [])

# --- Dateien herunterladen und zusammenführen ---
def merge_and_upload(service, source_folder_id, target_folder_id, prefix):
    pdfs = list_pdfs(service, source_folder_id)
    if not pdfs:
        print(f"⚠️ Keine PDFs in {prefix} gefunden.")
        return "Keine PDFs gefunden."

    merger = PdfMerger()
    temp_files = []

    for pdf in pdfs:
        file_id = pdf["id"]
        file_name = pdf["name"]
        request = service.files().get_media(fileId=file_id)
        fh = io.BytesIO()
        downloader = MediaIoBaseDownload(fh, request)
        done = False
        while not done:
            _, done = downloader.next_chunk()
        fh.seek(0)
        temp_path = f"/tmp/{file_name}"
        with open(temp_path, "wb") as f:
            f.write(fh.read())
        merger.append(temp_path)
        temp_files.append(temp_path)

    merged_filename = f"{prefix}_gesamt.pdf"
    merged_path = f"/tmp/{merged_filename}"
    merger.write(merged_path)
    merger.close()

    # --- Upload in Archiv ---
    file_metadata = {
        "name": merged_filename,
        "parents": [target_folder_id]
    }
    media = MediaFileUpload(merged_path, mimetype="application/pdf")
    service.files().create(body=file_metadata, media_body=media, fields="id").execute()

    for path in temp_files:
        os.remove(path)
    os.remove(merged_path)

    return f"✅ {merged_filename} erfolgreich erstellt und hochgeladen!"

# --- Route: Test ---
@app.route('/')
def home():
    return "🚀 Cloud Run PDF Merger läuft!"

# --- Route: Merge ausführen ---
@app.route('/merge')
def run_merge():
    try:
        service = get_drive_service()
        # Lieferscheine zusammenführen
        result1 = merge_and_upload(
            service,
            FOLDER_IDS["LIEFERSCHEIN"],
            FOLDER_IDS["LIEFERSCHEIN_ARCHIV_2"],
            "Lieferschein"
        )
        # Etiketten zusammenführen
        result2 = merge_and_upload(
            service,
            FOLDER_IDS["ETIKETTEN"],
            FOLDER_IDS["ETIKETTEN_ARCHIV_2"],
            "Etiketten"
        )
        return f"{result1}<br>{result2}"
    except Exception as e:
        return f"❌ Fehler: {str(e)}"

# --- Flask starten ---
if _name_ == '_main_':
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port)

