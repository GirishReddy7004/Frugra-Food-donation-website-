from app import app, log_user_activity, User
from datetime import datetime

def test():
    with app.app_context():
        # Create a dummy user object
        class DummyUser:
            id = 999
            username = 'test_script'
            email = 'test_script@example.com'
            user_type = 'public'
            
        user = DummyUser()
        print("Calling log_user_activity...")
        log_user_activity(user, 'TEST_ACTION')
        print("Call complete.")

if __name__ == "__main__":
    test()
