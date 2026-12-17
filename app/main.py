from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, EmailStr, Field, field_validator
app = FastAPI(title="MDCAT Student Registration API")
students = {}
class StudentRegistration(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=64)
    target_score: int = Field(ge=1, le=200)
    @field_validator("full_name")
    @classmethod
    def name_not_blank(cls, value):
        value=value.strip()
        if not value: raise ValueError("Name cannot be blank")
        return value
@app.get("/health")
def health(): return {"status":"ok"}
@app.post("/students", status_code=201)
def register_student(student: StudentRegistration):
    key=str(student.email).lower()
    if key in students: raise HTTPException(409, "Student already registered")
    students[key]=student.model_dump()
    return {"message":"Student registered successfully", "email":key, "target_score":student.target_score}
@app.get("/students/{email}")
def get_student(email: str):
    student=students.get(email.lower())
    if not student: raise HTTPException(404, "Student not found")
    return {"full_name":student["full_name"], "email":student["email"], "target_score":student["target_score"]}
