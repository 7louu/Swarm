from pydantic import BaseModel

#the agent who sent the message
class Sender(BaseModel):
    id: str
    name: str
    email: str

#the user who sent the message
class Contact(BaseModel):
    id: str
    name: str