import io
import pickle
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload, MediaFileUpload
from google.auth.transport.requests import Request
from PyPDF2 import PdfMerger
import os
import tempfile

# === Google Drive Ordner-IDs ===
FOLDER_IDS = {
    "LIEFERSCHEIN": "1It-RvOLasPAo7eFAond6sFNuUAARLNVd",
    "LIEFERSCHEIN_ARCHIV_1": "13A_Pg27Va_x1e-3gVFUzXuDr1LhVHEgc",
    "LIEFERSCHEIN_ARCHIV_2": "1mhLMgsBNv4q6OO1AWq3sZBiKkKlCc_DV",
    "ETIKETTEN": "14UWRRrHD0uGIpR71WkXb7Rqq5JyIGAia",
    "ETIKETTEN_ARCHIV_1": "1AKRaS944FkmP4VKbTsInLXIp_hRLO6VH",
    "ETIKETTEN_ARCHIV_2": "16qeoKAkHG2PEgdTJVNFmrugIqFxMOiw1"
}

# === Verbindung zu Google Drive ===
def get_drive_service():
    creds = None
    if os.path.exists("token.pkl"):
        with open("token.pkl", "rb") as token:
            creds = pickle.load(token)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("drive", "v3", credentials=creds)

# === Dateien aus einem Drive-Ordner holen ===
def list_pdfs(service, folder_id):
    results = service.files().list(
        q=f"'{folder_id}' in parents and mimeType='application/pdf' and trashed=false",
        fields="files(id, name)"
    ).execute()
    return results.get("files", [])

# === PDF-Datei herunterladen ===
def download_pdf(service, file_id, local_path):
    request = service.files().get_media(fileId=file_id)
    with open(local_path, "wb") as f:
        downloader = MediaIoBaseDownload(f, request)
        done = False
        while not done:
            status, done = downloader.next_chunk()
    print(f"⬇️ Heruntergeladen: {local_path}")

# === PDF-Datei hochladen ===
def upload_pdf(service, folder_id, local_path, new_name):
    file_metadata = {"name": new_name, "parents": [folder_id]}
    media = MediaFileUpload(local_path, mimetype="application/pdf")
    uploaded = service.files().create(
        body=file_metadata,
        media_body=media,
        fields="id"
    ).execute()
    print(f"☁️ Hochgeladen: {new_name} -> {uploaded.get('id')}")
    return uploaded.get("id")

# === PDF-Datei verschieben ===
def move_file(service, file_id, target_folder_id):
    file = service.files().get(fileId=file_id, fields="parents").execute()
    previous_parents = ",".join(file.get("parents"))
    service.files().update(
        fileId=file_id,
        addParents=target_folder_id,
        removeParents=previous_parents,
        fields="id, parents"
    ).execute()
    print(f"📂 Datei verschoben -> {target_folder_id}")

# === Nächste Nummer im Archiv ermitteln ===
def get_next_number(service, folder_id, prefix):
    files = list_pdfs(service, folder_id)
    numbers = []
    for f in files:
        name = f["name"]
        if name.startswith(prefix) and name.endswith(".pdf"):
            try:
                num = int(name.replace(prefix, "").replace(".pdf", ""))
                numbers.append(num)
            except:
                pass
    return max(numbers) + 1 if numbers else 1

# === Hauptfunktion zum Zusammenführen ===
def merge_from_drive(service, source_id, archive1_id, archive2_id, prefix):
    pdf_files = list_pdfs(service, source_id)
    if not pdf_files:
        print(f"⚠️ Keine PDFs in {prefix} gefunden.")
        return

    with tempfile.TemporaryDirectory() as tmpdir:
        merger = PdfMerger()
        local_paths = []

        # Alle PDFs herunterladen und zusammenfügen
        for pdf in pdf_files:
            local_path = os.path.join(tmpdir, pdf["name"])
            download_pdf(service, pdf["id"], local_path)
            merger.append(local_path)
            local_paths.append((pdf["id"], local_path))

        # Ausgabe erstellen
        number = get_next_number(service, archive2_id, prefix)
        output_name = f"{prefix}{number}.pdf"
        output_path = os.path.join(tmpdir, output_name)
        merger.write(output_path)
        merger.close()

        print(f"✅ Zusammengeführt: {output_name}")

        # Ergebnis nach Archiv 2 hochladen
        upload_pdf(service, archive2_id, output_path, output_name)

        # Ursprungsdateien nach Archiv 1 verschieben
        for file_id, _ in local_paths:
            move_file(service, file_id, archive1_id)

# === Main ===
def main():
    print("🚀 Starte Cloud-Zusammenführung über Google Drive...")

    service = get_drive_service()

    # Lieferscheine
    merge_from_drive(
        service,
        FOLDER_IDS["LIEFERSCHEIN"],
        FOLDER_IDS["LIEFERSCHEIN_ARCHIV_1"],
        FOLDER_IDS["LIEFERSCHEIN_ARCHIV_2"],
        "Lieferschein_"
    )

    # Versandetiketten
    merge_from_drive(
        service,
        FOLDER_IDS["ETIKETTEN"],
        FOLDER_IDS["ETIKETTEN_ARCHIV_1"],
        FOLDER_IDS["ETIKETTEN_ARCHIV_2"],
        "Etiketten_"
    )

    print("🎉 Fertig – alle PDFs aus Drive verarbeitet, archiviert und neu erstellt!")

if __name__ == "__main__":
    main()


