from app import app, db, User

def export_users():
    with app.app_context():
        users = User.query.all()
        with open('users_dump.txt', 'w') as f:
            f.write(f"{'ID':<5} {'Username':<20} {'Email':<30} {'Type':<15} {'Credits':<10}\n")
            f.write("-" * 80 + "\n")
            for user in users:
                f.write(f"{user.id:<5} {user.username:<20} {user.email:<30} {user.user_type:<15} {user.carbon_credits:<10}\n")
    print("User details exported to users_dump.txt")

if __name__ == "__main__":
    export_users()
