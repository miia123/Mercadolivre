import requests
import sys
import json
from datetime import datetime, timedelta

class LobotecAPITester:
    def __init__(self, base_url="https://335b995c-57b6-4b90-8a19-ae5f95281a6b.preview.emergentagent.com"):
        self.base_url = base_url
        self.token = None
        self.tests_run = 0
        self.tests_passed = 0
        self.user_data = None

    def run_test(self, name, method, endpoint, expected_status, data=None, headers=None):
        """Run a single API test"""
        url = f"{self.base_url}/{endpoint}"
        default_headers = {'Content-Type': 'application/json'}
        
        if self.token:
            default_headers['Authorization'] = f'Bearer {self.token}'
        
        if headers:
            default_headers.update(headers)

        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=default_headers, timeout=10)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=default_headers, timeout=10)
            elif method == 'DELETE':
                response = requests.delete(url, headers=default_headers, timeout=10)

            success = response.status_code == expected_status
            if success:
                self.tests_passed += 1
                print(f"✅ Passed - Status: {response.status_code}")
                try:
                    response_data = response.json()
                    print(f"   Response: {json.dumps(response_data, indent=2)[:200]}...")
                except:
                    print(f"   Response: {response.text[:200]}...")
            else:
                print(f"❌ Failed - Expected {expected_status}, got {response.status_code}")
                print(f"   Response: {response.text[:200]}...")

            return success, response.json() if response.text and response.text.strip() else {}

        except requests.exceptions.Timeout:
            print(f"❌ Failed - Request timeout")
            return False, {}
        except requests.exceptions.ConnectionError:
            print(f"❌ Failed - Connection error")
            return False, {}
        except Exception as e:
            print(f"❌ Failed - Error: {str(e)}")
            return False, {}

    def test_health_check(self):
        """Test health endpoint"""
        success, response = self.run_test(
            "Health Check",
            "GET",
            "api/health",
            200
        )
        return success

    def test_root_endpoint(self):
        """Test root endpoint"""
        success, response = self.run_test(
            "Root Endpoint",
            "GET",
            "",
            200
        )
        return success

    def test_login_invalid_credentials(self):
        """Test login with invalid credentials"""
        success, response = self.run_test(
            "Login with Invalid Credentials",
            "POST",
            "api/auth/login",
            401,
            data={"email": "invalid@test.com", "password": "wrongpassword"}
        )
        return success

    def test_login_demo_credentials(self):
        """Test login with demo credentials"""
        success, response = self.run_test(
            "Login with Demo Credentials",
            "POST",
            "api/auth/login",
            200,
            data={"email": "admin@lobotec.com", "password": "admin123"}
        )
        
        if success and 'access_token' in response:
            self.token = response['access_token']
            self.user_data = response.get('user', {})
            print(f"   Token obtained: {self.token[:20]}...")
            print(f"   User: {self.user_data}")
            return True
        return False

    def test_get_current_user(self):
        """Test getting current user info"""
        if not self.token:
            print("❌ No token available for user info test")
            return False
            
        success, response = self.run_test(
            "Get Current User Info",
            "GET",
            "api/auth/me",
            200
        )
        return success

    def test_create_appointment(self):
        """Test creating a new appointment"""
        if not self.token:
            print("❌ No token available for appointment creation")
            return False

        # Create appointment for tomorrow
        tomorrow = (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d')
        
        appointment_data = {
            "client_name": "João Silva",
            "client_phone": "(11) 99999-9999",
            "appointment_date": tomorrow,
            "appointment_time": "14:30",
            "payment_method": "PIX",
            "notes": "Manutenção preventiva do equipamento"
        }

        success, response = self.run_test(
            "Create Appointment",
            "POST",
            "api/appointments",
            200,
            data=appointment_data
        )
        
        if success and 'id' in response:
            self.appointment_id = response['id']
            print(f"   Appointment ID: {self.appointment_id}")
            return True
        return False

    def test_get_appointments(self):
        """Test getting all appointments"""
        if not self.token:
            print("❌ No token available for getting appointments")
            return False
            
        success, response = self.run_test(
            "Get All Appointments",
            "GET",
            "api/appointments",
            200
        )
        
        if success and 'appointments' in response:
            appointments_count = len(response['appointments'])
            print(f"   Found {appointments_count} appointments")
            return True
        return False

    def test_delete_appointment(self):
        """Test deleting an appointment"""
        if not self.token:
            print("❌ No token available for appointment deletion")
            return False
            
        if not hasattr(self, 'appointment_id'):
            print("❌ No appointment ID available for deletion test")
            return False

        success, response = self.run_test(
            "Delete Appointment",
            "DELETE",
            f"api/appointments/{self.appointment_id}",
            200
        )
        return success

    def test_register_new_user(self):
        """Test user registration"""
        timestamp = datetime.now().strftime('%H%M%S')
        test_user_data = {
            "email": f"test_user_{timestamp}@test.com",
            "password": "TestPass123!",
            "name": f"Test User {timestamp}"
        }

        success, response = self.run_test(
            "Register New User",
            "POST",
            "api/auth/register",
            200,
            data=test_user_data
        )
        
        if success and 'access_token' in response:
            print(f"   New user registered: {test_user_data['email']}")
            return True
        return False

    def test_unauthorized_access(self):
        """Test accessing protected endpoint without token"""
        # Temporarily remove token
        temp_token = self.token
        self.token = None
        
        success, response = self.run_test(
            "Unauthorized Access to Appointments",
            "GET",
            "api/appointments",
            401
        )
        
        # Restore token
        self.token = temp_token
        return success

def main():
    print("🚀 Starting Lobotec Manutenções API Tests")
    print("=" * 50)
    
    tester = LobotecAPITester()
    
    # Test sequence
    tests = [
        ("Health Check", tester.test_health_check),
        ("Root Endpoint", tester.test_root_endpoint),
        ("Invalid Login", tester.test_login_invalid_credentials),
        ("Demo Login", tester.test_login_demo_credentials),
        ("Current User Info", tester.test_get_current_user),
        ("Unauthorized Access", tester.test_unauthorized_access),
        ("Create Appointment", tester.test_create_appointment),
        ("Get Appointments", tester.test_get_appointments),
        ("Delete Appointment", tester.test_delete_appointment),
        ("Register New User", tester.test_register_new_user),
    ]
    
    for test_name, test_func in tests:
        try:
            test_func()
        except Exception as e:
            print(f"❌ {test_name} failed with exception: {str(e)}")
    
    # Print final results
    print("\n" + "=" * 50)
    print(f"📊 FINAL RESULTS")
    print(f"Tests Run: {tester.tests_run}")
    print(f"Tests Passed: {tester.tests_passed}")
    print(f"Tests Failed: {tester.tests_run - tester.tests_passed}")
    print(f"Success Rate: {(tester.tests_passed/tester.tests_run)*100:.1f}%")
    
    if tester.tests_passed == tester.tests_run:
        print("🎉 All tests passed!")
        return 0
    else:
        print("⚠️  Some tests failed!")
        return 1

if __name__ == "__main__":
    sys.exit(main())