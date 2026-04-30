import unittest
from app import app, db, User, Order, Ingredient
from werkzeug.security import generate_password_hash

class FastFoodAppTestCase(unittest.TestCase):
    def setUp(self):
        app.config['TESTING'] = True
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        app.config['WTF_CSRF_ENABLED'] = False
        self.app = app.test_client()
        with app.app_context():
            db.create_all()
            # Add some ingredients
            ingredients = [
                Ingredient(name='xamir', level='default', price=5000),
                Ingredient(name='xamir', level='extra', price=10000),
                Ingredient(name='piyoz', level='none', price=0),
                Ingredient(name='piyoz', level='default', price=2000),
                Ingredient(name='piyoz', level='extra', price=4000),
                # Add more as needed for the test
                Ingredient(name='ketchup', level='default', price=2000),
                Ingredient(name='mayonez', level='default', price=2000),
                Ingredient(name='pomidor', level='default', price=3000),
                Ingredient(name='bodring', level='default', price=3000),
                Ingredient(name='mol_gosht', level='default', price=15000),
                Ingredient(name='sir', level='default', price=7000),
                Ingredient(name='salat_bargi', level='default', price=1000),
            ]
            db.session.bulk_save_objects(ingredients)
            db.session.commit()

    def tearDown(self):
        with app.app_context():
            db.session.remove()
            db.drop_all()

    def login(self, username, password):
        return self.app.post('/login', data=dict(
            username=username,
            password=password
        ), follow_redirects=True)

    def test_full_lifecycle(self):
        # 1. Sign up
        self.app.post('/signup', data=dict(
            username='admin',
            password='password'
        ), follow_redirects=True)

        # 2. Make admin
        with app.app_context():
            user = User.query.filter_by(username='admin').first()
            user.is_admin = True
            db.session.commit()

        # 3. Login
        self.login('admin', 'password')

        # 4. Create an order
        self.app.post('/order', data={
            'piyoz': 'default',
            'ketchup': 'default',
            'mayonez': 'default',
            'pomidor': 'default',
            'bodring': 'default',
            'mol_gosht': 'default',
            'sir': 'default',
            'salat_bargi': 'default'
        }, follow_redirects=True)

        with app.app_context():
            order = Order.query.first()
            order_id = order.id

        # 5. Verify it appears in pending (index and chef)
        response = self.app.get('/')
        self.assertIn(b'Jarayondagi buyurtmalar', response.data)
        self.assertIn(f'Buyurtma #{order_id}'.encode(), response.data)

        response = self.app.get('/chef')
        self.assertIn(f'#{order_id}'.encode(), response.data)
        self.assertIn(b'TAYYOR ?', response.data)

        # 6. Mark it as completed
        self.app.get(f'/complete_order/{order_id}', follow_redirects=True)

        # 7. Verify it appears in history and NOT in pending
        response = self.app.get('/')
        self.assertIn(b'Buyurtmalar tarixi', response.data)
        # Pending section should be empty
        self.assertIn(b'Hozirda faol buyurtmalar yo\'q.', response.data)

        # 8. Verify admin dashboard metrics
        response = self.app.get('/admin')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Jami tushum', response.data)
        self.assertIn(b'40,000 so\'m', response.data) # 35k base + 5k dough = 40k
        self.assertIn(b'1 ta', response.data) # 1 order
        self.assertIn(b'1 nafar', response.data) # 1 user

if __name__ == '__main__':
    unittest.main()
