# from database import thread_db

# agentic-file-processor/user_zzbgysrx/thread_tzct2ewa/

thread_id = "thread_tzct2ewa"
user_id = "user_zzbgysrx"

# thread_id = "thread_g40yukla"
# user_id = "user_u6i6lrfb"

# # get all the messages in the thread
# messages = thread_db.get_thread_messages(thread_id, user_id)

# # # print the messages in the thread
# # for i, msg in enumerate(messages, 1):
# #     print(f"Message {i}: {msg}")


# # only keep the messages text
# for i in messages:
#     print(i["text"])    



from database import thread_db
from models.thread import Thread
from agents.graph import run


row = thread_db.get_thread(thread_id, user_id)
thread = Thread.from_row(row)

# print the thread data

# print(f"Thread ID: {thread.thread_id}")
# print(f"User ID: {thread.user_id}")
# print(f"File Name: {thread.file_name}")
# print(f"R2 Key: {thread.r2_key}")
# print(f"Created At: {thread.created_at}")
# print(f"Updated At: {thread.updated_at}")
# print("Messages:")
# for i, msg in enumerate(thread.messages, 1):
#     print(f"  Message {i}: {msg.text} (timestamp: {msg.timestamp})")

import asyncio
import json

finalState = asyncio.run(run(thread))
print(json.dumps(finalState.model_dump(mode="json"), indent=2))
