from rest_framework.test import APITestCase, APIClient
from django.urls import reverse
from user_management.models import CustomUser, WEEMAEntities
from cluster_management.models import Cluster, SelfHelpGroup, Member

class RoleBasedAccessTest(APITestCase):
    def setUp(self):
        # Create users and profiles for each role
        self.super_admin = CustomUser.objects.create_user(
            username='superadmin', password='pass', user_type='super_admin', email='superadmin@example.com'
        )
        self.head_office_admin = CustomUser.objects.create_user(
            username='headoffice', password='pass', user_type='head_office_admin', email='headoffice@example.com'
        )
        self.report_super_admin = CustomUser.objects.create_user(
            username='reportadmin', password='pass', user_type='report_super_admin', email='reportadmin@example.com'
        )
        self.cluster_manager = CustomUser.objects.create_user(
            username='clusterman', password='pass', user_type='cluster_manager', email='clusterman@example.com'
        )
        self.facilitator = CustomUser.objects.create_user(
            username='facilitator', password='pass', user_type='facilitator', email='facilitator@example.com'
        )

        self.super_admin_profile = WEEMAEntities.objects.create(user=self.super_admin, date_of_birth='1990-01-01')
        self.head_office_admin_profile = WEEMAEntities.objects.create(user=self.head_office_admin, date_of_birth='1990-01-01')
        self.report_super_admin_profile = WEEMAEntities.objects.create(user=self.report_super_admin, date_of_birth='1990-01-01')
        self.cluster_manager_profile = WEEMAEntities.objects.create(user=self.cluster_manager, date_of_birth='1990-01-01')
        self.facilitator_profile = WEEMAEntities.objects.create(user=self.facilitator, date_of_birth='1990-01-01')

        # Create clusters
        self.cluster1 = Cluster.objects.create(
            cluster_name='Cluster 1',
            cluster_manager=self.cluster_manager_profile,
            office_level_admin=self.report_super_admin_profile,
            status='Active'
        )
        self.cluster2 = Cluster.objects.create(
            cluster_name='Cluster 2',
            cluster_manager=self.cluster_manager_profile,
            office_level_admin=self.head_office_admin_profile,
            status='Active'
        )

        # Create groups: group1 has only facilitator, group2 has only cluster
        self.group1 = SelfHelpGroup.objects.create(
            group_name='Group 1',
            facilitator=self.facilitator_profile,
            status='Active'
        )
        self.group2 = SelfHelpGroup.objects.create(
            group_name='Group 2',
            cluster=self.cluster2,
            status='Active'
        )

        # Members
        self.member1 = Member.objects.create(first_name='Alice', last_name='Smith', gender='Female', group=self.group1)
        self.member2 = Member.objects.create(first_name='Bob', last_name='Jones', gender='Male', group=self.group2)

        # Endpoints
        self.cluster_url = reverse('cluster-list')
        self.group_url = reverse('selfhelpgroup-list')
        self.member_url = reverse('member-list')

    def authenticate(self, user):
        self.client = APIClient()
        self.client.force_authenticate(user=user)

    def test_super_admin_access(self):
        self.authenticate(self.super_admin)
        resp = self.client.get(self.cluster_url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 2)

        resp = self.client.get(self.group_url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 2)

        resp = self.client.get(self.member_url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 2)

    def test_head_office_admin_access(self):
        self.authenticate(self.head_office_admin)
        resp = self.client.get(self.cluster_url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 2)

        resp = self.client.get(self.group_url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 2)

        resp = self.client.get(self.member_url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 2)

    def test_report_super_admin_access(self):
        self.authenticate(self.report_super_admin)
        # Should see only clusters where office_level_admin == self
        resp = self.client.get(self.cluster_url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 1)
        self.assertEqual(resp.data[0]['id'], str(self.cluster1.id))

        # Should see only groups in clusters where office_level_admin == self
        resp = self.client.get(self.group_url)
        self.assertEqual(resp.status_code, 200)
        # Only group2 is linked to a cluster (cluster2), but cluster2's office_level_admin is head_office_admin
        # So, report_super_admin should see only clusters/groups they administer
        # In this setup, only cluster1 is administered by report_super_admin, but no group is linked to cluster1
        self.assertEqual(len(resp.data), 0)

        # Should see only members in those groups (none in this setup)
        resp = self.client.get(self.member_url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 0)

    def test_cluster_manager_access(self):
        self.authenticate(self.cluster_manager)
        # Should see clusters they manage
        resp = self.client.get(self.cluster_url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 2)

        # Should see only groups in clusters they manage (group2 only)
        resp = self.client.get(self.group_url)
        self.assertEqual(resp.status_code, 200)
        group_ids = [g['id'] for g in resp.data]
        self.assertIn(str(self.group2.id), group_ids)
        self.assertNotIn(str(self.group1.id), group_ids)

        # Should see only members in those groups (member2 only)
        resp = self.client.get(self.member_url)
        self.assertEqual(resp.status_code, 200)
        member_ids = [m['id'] for m in resp.data]
        self.assertIn(str(self.member2.id), member_ids)
        self.assertNotIn(str(self.member1.id), member_ids)

    def test_facilitator_access(self):
        self.authenticate(self.facilitator)
        # Should see no clusters
        resp = self.client.get(self.cluster_url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 0)

        # Should see only groups where facilitator == self (group1 only)
        resp = self.client.get(self.group_url)
        self.assertEqual(resp.status_code, 200)
        group_ids = [g['id'] for g in resp.data]
        self.assertIn(str(self.group1.id), group_ids)
        self.assertNotIn(str(self.group2.id), group_ids)

        # Should see only members in those groups (member1 only)
        resp = self.client.get(self.member_url)
        self.assertEqual(resp.status_code, 200)
        member_ids = [m['id'] for m in resp.data]
        self.assertIn(str(self.member1.id), member_ids)
        self.assertNotIn(str(self.member2.id), member_ids)