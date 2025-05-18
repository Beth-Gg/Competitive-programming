from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APITestCase, APIClient
from rest_framework import status
from django.utils import timezone
from datetime import timedelta
from user_management.models import CustomUser, WEEMAEntities
from cluster_management.models import Cluster, SelfHelpGroup, Member
from data_collection.models import AnnualData, SixMonthData, AnnualChildrenStatus, AnnualSelfHelpGroupData

class AnalyticsEndpointsTest(APITestCase):
    def setUp(self):
        # Create users and profiles for each role
        self.super_admin = CustomUser.objects.create_user(
            username='superadmin', password='pass', user_type='super_admin', email='super@weema.com'
        )
        self.super_admin_profile = WEEMAEntities.objects.create(
            user=self.super_admin, date_of_birth='1990-01-01'
        )

        self.head_office_admin = CustomUser.objects.create_user(
            username='headoffice', password='pass', user_type='head_office_admin', email='head@weema.com'
        )
        self.head_office_admin_profile = WEEMAEntities.objects.create(
            user=self.head_office_admin, date_of_birth='1990-01-01'
        )

        self.cluster_manager = CustomUser.objects.create_user(
            username='clustermanager', password='pass', user_type='cluster_manager', email='cm@weema.com'
        )
        self.cluster_manager_profile = WEEMAEntities.objects.create(
            user=self.cluster_manager, date_of_birth='1990-01-01'
        )

        self.facilitator = CustomUser.objects.create_user(
            username='facilitator', password='pass', user_type='facilitator', email='fac@weema.com'
        )
        self.facilitator_profile = WEEMAEntities.objects.create(
            user=self.facilitator, date_of_birth='1990-01-01'
        )

        self.report_super_admin = CustomUser.objects.create_user(
            username='reportsuper', password='pass', user_type='report_super_admin', email='report@weema.com'
        )
        self.report_super_admin_profile = WEEMAEntities.objects.create(
            user=self.report_super_admin, date_of_birth='1990-01-01'
        )

        # Create clusters, groups, members
        self.cluster = Cluster.objects.create(
            cluster_name='Test Cluster',
            cluster_manager=self.cluster_manager_profile,
            office_level_admin=self.report_super_admin_profile,
            status='Active'
        )
        self.group = SelfHelpGroup.objects.create(
            group_name='Test Group',
            cluster=self.cluster,
            location='Test Location',
            region='Test Region',
            Zone='Test Zone',
            woreda='Test Woreda',
            status='Active'
        )
        self.member = Member.objects.create(
            first_name='John', last_name='Doe', group=self.group, hh_size=5, gender='Male'
        )

        # Data for analytics
        self.annual_data = AnnualData.objects.create(
            member=self.member, total_savings=1000, mortality_children_under_5=1, created_at=timezone.now()
        )
        self.six_month_data = SixMonthData.objects.create(
            member=self.member, iga_capital=500, loan_amount_received_shg=200, loan_amount_from_other_sources=50, created_at=timezone.now()
        )
        self.children_status = AnnualChildrenStatus.objects.create(
            member=self.member, child_1_school_status='enrolled', created_at=timezone.now()
        )
        self.group_status = AnnualSelfHelpGroupData.objects.create(
            group=self.group, expenditure_social_savings=100, created_at=timezone.now()
        )

        self.client = APIClient()

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    def test_system_level_report(self):
        self.authenticate(self.super_admin)
        url = reverse('system-level-report')
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertIn('total_shgs', resp.data)

    def test_cluster_level_report(self):
        self.authenticate(self.super_admin)
        url = reverse('cluster-level-report', args=[self.cluster.id])
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['cluster'], self.cluster.cluster_name)

    def test_group_level_report(self):
        self.authenticate(self.super_admin)
        url = reverse('group-level-report', args=[self.group.id])
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['group_name'], self.group.group_name)

    def test_dashboard_metrics(self):
        self.authenticate(self.super_admin)
        url = reverse('dashboard-report')
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertIn('total_clusters', resp.data)

    def test_loan_saving_report(self):
        self.authenticate(self.super_admin)
        url = reverse('loan_saving_report', args=['cluster', self.cluster.id])
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertIn('attachment;', resp._headers['content-disposition'][1])

    def test_member_data_report_group(self):
        self.authenticate(self.super_admin)
        url = reverse('group_member_report', args=[self.group.id])
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertIn('attachment;', resp._headers['content-disposition'][1])

    def test_member_data_report_cluster(self):
        self.authenticate(self.super_admin)
        url = reverse('cluster_member_report', args=[self.cluster.id])
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)

    def test_member_data_report_member(self):
        self.authenticate(self.super_admin)
        url = reverse('member_specific_report', args=[self.member.id])
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)

    def test_facilitator_analytics(self):
        self.authenticate(self.facilitator)
        url = reverse('facilitator-level-report', args=[self.facilitator_profile.id])
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertIn('facilitator', resp.data)

    def test_location_level_pdf(self):
        self.authenticate(self.super_admin)
        url = reverse('pdf_table_report')
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp['Content-Type'], 'application/pdf')

    def test_location_graphs_pdf(self):
        self.authenticate(self.super_admin)
        url = reverse('pdf_graph_heigh_level_report')
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp['Content-Type'], 'application/pdf')

    def test_group_financial_metrics_pdf(self):
        self.authenticate(self.super_admin)
        url = reverse('pdf_graph_quality_control_report')
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp['Content-Type'], 'application/pdf')

    def test_download_report_csv(self):
        self.authenticate(self.super_admin)
        url = reverse('dump_report_data')
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp['Content-Type'], 'text/csv')

    def test_download_full_database_zip(self):
        self.authenticate(self.super_admin)
        url = reverse('download_full_database')
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp['Content-Type'], 'application/zip')

    def test_filtered_summary_report(self):
        self.authenticate(self.super_admin)
        url = reverse('filtered-summary-report')
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertIn('total_shgs', resp.data)

    def test_filtered_members(self):
        self.authenticate(self.super_admin)
        url = reverse('filtered-members')
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertIsInstance(resp.data, list)

    def test_filtered_groups(self):
        self.authenticate(self.super_admin)
        url = reverse('filtered-groups')
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertIsInstance(resp.data, list)

    def test_group_financial_support(self):
        self.authenticate(self.super_admin)
        url = reverse('group-financial-support')
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertIn('total_social_support_for_members', resp.data)

    # Add more tests for filtering by date, region, zone, woreda, and for each user type as needed.