from storage.services import upload_file

LOCAL_PATH = r"C:\Users\pn46323\Desktop\Phase 2\agentic_file_processor\Pranjal_Nikhare-Year_End 2025_Summary.pdf"  # change this to your file
R2_KEY = "summary.pdf"


if __name__ == "__main__":
    key = upload_file(LOCAL_PATH, R2_KEY)
    print(f"Uploaded → {key}")
