import unittest
from app import app, db, User, Donation, Coupon
from werkzeug.security import generate_password_hash

class FrugraTestCase(unittest.TestCase):
    def setUp(self):
        app.config['TESTING'] = True
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        app.config['WTF_CSRF_ENABLED'] = False
        self.app = app.test_client()
        with app.app_context():
            db.create_all()

    def tearDown(self):
        with app.app_context():
            db.session.remove()
            db.drop_all()

    def test_user_registration(self):
        with app.app_context():
            user = User(username='testuser', email='test@example.com', password='password', user_type='public')
            db.session.add(user)
            db.session.commit()
            self.assertEqual(User.query.count(), 1)

    def test_donation_creation(self):
        with app.app_context():
            user = User(username='donor', email='donor@example.com', password='password', user_type='restaurant')
            db.session.add(user)
            db.session.commit()
            
            from datetime import datetime
            donation = Donation(food_item='Bread', quantity='10', expiry_date=datetime.now(), donor_id=user.id)
            db.session.add(donation)
            db.session.commit()
            self.assertEqual(Donation.query.count(), 1)

    def test_index_route(self):
        response = self.app.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Frugra', response.data)

if __name__ == '__main__':
    unittest.main()
