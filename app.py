import os
from datetime import datetime, timedelta, timezone
from typing import Generator
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import DateTime, ForeignKey, String, Text, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

DATABASE_URL=os.getenv("DATABASE_URL","sqlite:///./moonlight_forum.db")
SECRET_KEY=os.getenv("SECRET_KEY","local-development-only-change-this-secret")
if SECRET_KEY=="local-development-only-change-this-secret" and os.getenv("ENVIRONMENT")=="production":
    raise RuntimeError("Set a strong SECRET_KEY in production.")
engine=create_engine(DATABASE_URL,connect_args={"check_same_thread":False} if DATABASE_URL.startswith("sqlite") else {})
SessionLocal=sessionmaker(bind=engine,autoflush=False,autocommit=False)
class Base(DeclarativeBase): pass
class User(Base):
    __tablename__="users"
    id:Mapped[int]=mapped_column(primary_key=True)
    username:Mapped[str]=mapped_column(String(24),unique=True,index=True)
    email:Mapped[str]=mapped_column(String(254),unique=True,index=True)
    password_hash:Mapped[str]=mapped_column(String(255))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
class Post(Base):
    __tablename__="posts"
    id:Mapped[int]=mapped_column(primary_key=True)
    user_id:Mapped[int]=mapped_column(ForeignKey("users.id"))
    title:Mapped[str]=mapped_column(String(120))
    category:Mapped[str]=mapped_column(String(40))
    body:Mapped[str]=mapped_column(Text)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
Base.metadata.create_all(bind=engine)
passwords=CryptContext(schemes=["bcrypt"],deprecated="auto")
oauth2=OAuth2PasswordBearer(tokenUrl="/auth/login")
app=FastAPI(title="Moonlight Anime Studio Forum API",version="1.0.0")
origins=[x.strip() for x in os.getenv("ALLOWED_ORIGINS","http://localhost:8000").split(",") if x.strip()]
app.add_middleware(CORSMiddleware,allow_origins=origins,allow_credentials=False,allow_methods=["GET","POST"],allow_headers=["Authorization","Content-Type"])
def db_session()->Generator[Session,None,None]:
    db=SessionLocal()
    try: yield db
    finally: db.close()
class RegisterInput(BaseModel):
    username:str=Field(min_length=3,max_length=24,pattern=r"^[A-Za-z0-9_]+$")
    email:EmailStr
    password:str=Field(min_length=10,max_length=72)
class LoginInput(BaseModel):
    username:str=Field(min_length=3,max_length=24)
    password:str=Field(min_length=10,max_length=72)
class PostInput(BaseModel):
    title:str=Field(min_length=3,max_length=120)
    category:str=Field(min_length=2,max_length=40)
    body:str=Field(min_length=1,max_length=5000)
def issue_token(user:User)->str:
    return jwt.encode({"sub":str(user.id),"exp":datetime.now(timezone.utc)+timedelta(hours=12)},SECRET_KEY,algorithm="HS256")
def current_user(token:str=Depends(oauth2),db:Session=Depends(db_session))->User:
    try: user_id=int(jwt.decode(token,SECRET_KEY,algorithms=["HS256"]).get("sub",""))
    except (JWTError,ValueError): raise HTTPException(status_code=401,detail="Invalid or expired login.")
    user=db.get(User,user_id)
    if not user: raise HTTPException(status_code=401,detail="Account not found.")
    return user
@app.get("/health")
def health(): return {"status":"ok","service":"moonlight-forum-api"}
@app.post("/auth/register")
def register(data:RegisterInput,db:Session=Depends(db_session)):
    username=data.username.strip();email=data.email.lower().strip()
    if db.scalar(select(User).where((User.username==username)|(User.email==email))):
        raise HTTPException(status_code=409,detail="That username or email is already registered.")
    user=User(username=username,email=email,password_hash=passwords.hash(data.password))
    db.add(user);db.commit();db.refresh(user)
    return {"access_token":issue_token(user),"token_type":"bearer","username":user.username}
@app.post("/auth/login")
def login(data:LoginInput,db:Session=Depends(db_session)):
    user=db.scalar(select(User).where(User.username==data.username.strip()))
    if not user or not passwords.verify(data.password,user.password_hash):
        raise HTTPException(status_code=401,detail="Username or password is incorrect.")
    return {"access_token":issue_token(user),"token_type":"bearer","username":user.username}
@app.get("/posts")
def list_posts(db:Session=Depends(db_session)):
    posts=db.scalars(select(Post).order_by(Post.created_at.desc()).limit(100)).all()
    users={u.id:u.username for u in db.scalars(select(User)).all()}
    return [{"id":p.id,"title":p.title,"category":p.category,"body":p.body,"author":users.get(p.user_id,"Member"),"created_at":p.created_at.isoformat()} for p in posts]
@app.post("/posts",status_code=status.HTTP_201_CREATED)
def create_post(data:PostInput,user:User=Depends(current_user),db:Session=Depends(db_session)):
    allowed={"Studio News","Character Lounge","Art & Wallpapers","General Chat"}
    if data.category not in allowed: raise HTTPException(status_code=400,detail="Choose a valid forum category.")
    post=Post(user_id=user.id,title=data.title.strip(),category=data.category,body=data.body.strip())
    db.add(post);db.commit();db.refresh(post)
    return {"id":post.id,"title":post.title,"category":post.category,"body":post.body,"author":user.username,"created_at":post.created_at.isoformat()}
