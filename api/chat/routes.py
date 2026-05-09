import json

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from database import thread_db
from storage.services import upload_bytes

router = APIRouter(prefix="/chat", tags=["chat"])


# ---------------------------------------------------------------------------
# Upload API
# ---------------------------------------------------------------------------

@router.post("/upload")
async def upload_file(
    user_id: str = Form(...),
    thread_id: str = Form(...),
    file: UploadFile = File(...),
):
    data = await file.read()
    r2_key = f"{user_id}/{thread_id}/{file.filename}"
    upload_bytes(data, r2_key)

    row = thread_db.add_thread_file(thread_id, user_id, file.filename, r2_key)

    return {
        "thread_id": thread_id,
        "user_id": user_id,
        "file_name": file.filename,
        "r2_key": r2_key,
        "total_files": len(json.loads(row["files"])),
    }


# ---------------------------------------------------------------------------
# Message API
# ---------------------------------------------------------------------------

class MessageRequest(BaseModel):
    thread_id: str
    user_id: str
    message: str


@router.post("/message")
def send_message(body: MessageRequest):
    row = thread_db.append_message(body.thread_id, body.user_id, body.message)
    messages = json.loads(row["messages"])

    # get all the messages in the thread
    thread_db.get_thread_messages(body.thread_id, body.user_id)

    # print the messages in the thread    
    for i, msg in enumerate(messages, 1):
        print(f"Message {i}: {msg}")

    

    return {
        "thread_id": body.thread_id,
        "user_id": body.user_id,
        "message": body.message,
        "total_messages": len(messages),
    }


@router.get("/thread/{user_id}/{thread_id}")
def get_thread(user_id: str, thread_id: str):
    row = thread_db.get_thread(thread_id, user_id)
    if not row:
        raise HTTPException(status_code=404, detail="Thread not found.")
    messages = json.loads(row["messages"] or "[]")
    files = json.loads(row["files"] or "[]")
    return {
        "thread_id": thread_id,
        "user_id": user_id,
        "files": files,
        "messages": messages,
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }
