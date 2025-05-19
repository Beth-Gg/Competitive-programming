from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APITestCase, APIClient
from rest_framework import status
from user_management.models import CustomUser, WEEMAEntities
from django.utils import timezone
from datetime import date

class UserManagementAPITest(APITestCase):
    def setUp(self):
        self.client = APIClient()
        self.user_data = {
            "username": "testuser",
            "first_name": "Test",
            "last_name": "User",
            "email": "testuser@example.com",
            "password": "testpass123",
            "user_type": "facilitator",
            "can_download_report": True
        }
        self.super_admin_data = {
            "username": "superadmin",
            "first_name": "Super",
            "last_name": "Admin",
            "email": "superadmin@example.com",
            "password": "superpass123",
            "user_type": "super_admin",
            "can_download_report": True
        }
        self.profile_data = {
            "date_of_birth": "1990-01-01",
            "phone_number": "123456789",
            "gender": "Male",
            "address": "Test Address",
            "national_id": "NID123",
            "profile_picture": "http://example.com/pic.jpg",
            "verification_note": "Test note",
            "verified": True,
            "verification_date": "2025-05-18T08:24:02.866Z"
        }

    def test_create_user(self):
        url = reverse('user-list')
        resp = self.client.post(url, self.user_data, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data['username'], self.user_data['username'])
        self.assertEqual(resp.data['user_type'], self.user_data['user_type'])

    def test_create_super_admin_user(self):
        url = reverse('user-list')
        resp = self.client.post(url, self.super_admin_data, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(resp.data['user_type'], 'super_admin')
        user = CustomUser.objects.get(username='superadmin')
        self.assertTrue(user.is_superuser)

    def test_create_weemaentities_profile(self):
        # First create a user
        user_url = reverse('user-list')
        resp = self.client.post(user_url, self.user_data, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        user_id = resp.data['id']

        # Now create a profile for that user
        profile_url = reverse('weema-entities-list')
        profile_payload = {
            "user": {
                **self.user_data,
                "id": user_id
            },
            **self.profile_data
        }
        resp2 = self.client.post(profile_url, profile_payload, format='json')
        self.assertEqual(resp2.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp2.data['user']['username'], self.user_data['username'])
        self.assertEqual(resp2.data['gender'], self.profile_data['gender'])

    def test_update_weemaentities_profile(self):
        # Create user and profile
        user_url = reverse('user-list')
        resp = self.client.post(user_url, self.user_data, format='json')
        user_id = resp.data['id']
        profile_url = reverse('weema-entities-list')
        profile_payload = {
            "user": {
                **self.user_data,
                "id": user_id
            },
            **self.profile_data
        }
        resp2 = self.client.post(profile_url, profile_payload, format='json')
        profile_id = resp2.data['id']

        # Update profile
        update_url = reverse('weema-entities-detail', args=[profile_id])
        update_data = {"address": "New Address"}
        resp3 = self.client.patch(update_url, update_data, format='json')
        self.assertEqual(resp3.status_code, status.HTTP_200_OK)
        self.assertEqual(resp3.data['address'], "New Address")

    def test_list_users_and_profiles(self):
        # Create a user and profile
        user_url = reverse('user-list')
        self.client.post(user_url, self.user_data, format='json')
        profile_url = reverse('weema-entities-list')
        self.client.post(profile_url, {
            "user": self.user_data,
            **self.profile_data
        }, format='json')

        # List users
        resp = self.client.get(user_url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(resp.data), 1)

        # List profiles
        resp2 = self.client.get(profile_url)
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(resp2.data), 1)

    def test_search_and_filter_users(self):
        user_url = reverse('user-list')
        self.client.post(user_url, self.user_data, format='json')
        # Search by username
        resp = self.client.get(user_url + '?search=testuser')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(any(u['username'] == 'testuser' for u in resp.data))

        # Filter by user_type
        resp2 = self.client.get(user_url + '?user_type=facilitator')
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)
        self.assertTrue(all(u['user_type'] == 'facilitator' for u in resp2.data))

    def test_search_and_filter_profiles(self):
        user_url = reverse('user-list')
        self.client.post(user_url, self.user_data, format='json')
        profile_url = reverse('weema-entities-list')
        self.client.post(profile_url, {
            "user": self.user_data,
            **self.profile_data
        }, format='json')

        # Search by phone_number
        resp = self.client.get(profile_url + '?search=123456789')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(any(p['phone_number'] == '123456789' for p in resp.data))

        # Filter by gender
        resp2 = self.client.get(profile_url + '?gender=Male')
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)
        self.assertTrue(all(p['gender'] == 'Male' for p in resp2.data))

    def test_change_password_validation(self):
        # Create user
        user = CustomUser.objects.create_user(
            username='changepass', password='oldpass123', user_type='facilitator', email='changepass@example.com'
        )
        url = reverse('user-list')
        # Simulate password change serializer
        from user_management.serializers import ChangePasswordSerializer
        data = {
            "old_password": "oldpass123",
            "new_password": "newpass456",
            "confirm_password": "newpass456"
        }
        serializer = ChangePasswordSerializer(data=data)
        self.assertTrue(serializer.is_valid())

        # Test mismatch
        data2 = {
            "old_password": "oldpass123",
            "new_password": "newpass456",
            "confirm_password": "wrong"
        }
        serializer2 = ChangePasswordSerializer(data=data2)
        self.assertFalse(serializer2.is_valid())
        self.assertIn('confirm_password', serializer2.errors)