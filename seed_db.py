from db import init_db, get_session
from cli_orange.data.models import User

def seed():
    session = get_session()
    # example seed user (adjust fields if your User model differs)
    if not session.query(User).filter_by(username="admin").first():
        session.add(User(username="admin", password="admin123"))
        session.commit()
    session.close()

if __name__ == "__main__":
    init_db()
    seed()
    print("DB seeded.")
