from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base, relationship
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey
from datetime import datetime
from config import Config # Import your Config

engine = create_engine(Config.SQLALCHEMY_DATABASE_URI)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class User(Base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(120), unique=True, index=True, nullable=False)
    is_subscribed = Column(Boolean, default=True)
    # New for magic link
    magic_link_token = Column(String(256), unique=True, nullable=True)
    token_expiration = Column(DateTime, nullable=True)

    preferences = relationship("Preference", back_populates="user", cascade="all, delete-orphan")
    sent_articles = relationship("SentArticle", back_populates="user", cascade="all, delete-orphan")
    saved_articles = relationship("SavedArticle", back_populates="user", cascade="all, delete-orphan") # New for saved articles

    def __repr__(self):
        return f"<User {self.email}>"

class Preference(Base):
    __tablename__ = 'preferences'
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey('users.id'))
    category = Column(String(100), nullable=False) # e.g., 'Politics', 'Technology', 'Science'

    user = relationship("User", back_populates="preferences")

    def __repr__(self):
        return f"<Preference {self.category} for User {self.user_id}>"

class SentArticle(Base):
    __tablename__ = 'sent_articles'
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    # Storing a hash of the URL to identify unique articles
    article_hash = Column(String(256), nullable=False)
    sent_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="sent_articles")

    def __repr__(self):
        return f"<SentArticle {self.article_hash[:10]} to User {self.user_id} at {self.sent_at}>"

# New Model for Saved Articles
class SavedArticle(Base):
    __tablename__ = 'saved_articles'
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    article_hash = Column(String(256), unique=False, nullable=False) # Not unique globally, but unique per user+article
    title = Column(String(500), nullable=False)
    url = Column(String(500), nullable=False)
    image = Column(String(500), nullable=True)
    saved_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="saved_articles")

    def __repr__(self):
        return f"<SavedArticle {self.title[:50]} by User {self.user_id}>"


def create_db_and_tables():
    Base.metadata.create_all(engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()