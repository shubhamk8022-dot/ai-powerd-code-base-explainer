from fastapi import HTTPException

from LLM.src.pipeline import ask

from .db import Conversation, Message, Project, history, now


def project_for(db, pid):
    project = db.get(Project, pid)
    if project is None:
        raise HTTPException(404, "Project not found.")
    return project


def conversation_for(db, pid, cid):
    thread = db.get(Conversation, cid)
    if not thread or thread.project_id != pid:
        raise HTTPException(404, "Conversation not found.")
    return thread


def chat(db, worker, generator, pid, data):
    with worker.locks[pid]:
        project = project_for(db, pid)
        if not project.collection:
            raise HTTPException(409, "Wait for indexing to finish first.")
        thread = (
            conversation_for(db, pid, data.conversation_id)
            if data.conversation_id
            else None
        )
        recent = history(db, thread.id, 6) if thread else []
        db.commit()  # Release the SQL connection while waiting for inference.
        content, citations = ask(
            project, data.question, recent, worker.store, worker.encoder, generator
        )
        if not thread:
            thread = Conversation(project_id=pid, title=data.question[:90])
            db.add(thread)
            db.flush()
        n = recent[-1].sequence + 1 if recent else 0
        messages = [
            Message(
                conversation_id=thread.id,
                sequence=n,
                role="user",
                content=data.question,
            ),
            Message(
                conversation_id=thread.id,
                sequence=n + 1,
                role="assistant",
                content=content,
                citations=citations,
            ),
        ]
        db.add_all(messages)
        thread.updated_at = now()
        db.commit()
        return messages
