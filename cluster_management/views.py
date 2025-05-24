from rest_framework.viewsets import ModelViewSet
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter

from data_collection.pagination import CustomPageNumberPagination
from .models import Cluster, SelfHelpGroup, Member
from user_management.models import WEEMAEntities
from .serializers import ClusterSerializer, SelfHelpGroupSerializer, MemberSerializer
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
 
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.core.exceptions import ObjectDoesNotExist
from rest_framework.response import Response
from django.db.models import Q
from django.utils.dateparse import parse_datetime, parse_date
from django.db.models.functions import Concat
from django.db.models import Value as V






# Cluster ViewSet
class ClusterViewSet(ModelViewSet):
    queryset = Cluster.objects.all().order_by('-updated_at')
    serializer_class = ClusterSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['status', 'location', 'cluster_manager']
    search_fields = ['cluster_name', 'location']
    ordering_fields = ['cluster_name', 'total_groups', 'created_at', 'updated_at']
    
    def get_queryset(self):
        print("getting clusters")
        queryset = Cluster.objects.all().order_by('-updated_at')
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')

        # elif start_date:
        #     queryset = queryset.filter(created_at__gte=start_date)
        # elif end_date:
        #     queryset = queryset.filter(created_at__lte=end_date)


        # return queryset
        user = self.request.user
        if user.user_type == "super_admin" or user.user_type == "head_office_admin":
            if start_date and end_date:
                # start_date_obj = parse_date(start_date)
                # end_date_obj = parse_date(end_date)
                # if start_date_obj and end_date_obj:
                queryset = queryset.filter(created_at__date__range=[start_date, end_date])
            return queryset
        print(user.id)
        entity = WEEMAEntities.objects.filter(user_id=user.id).first()
        if not entity:
            return Cluster.objects.none()
        entity_id = entity.id
        print("entity", entity_id)
        user_type = entity.user.user_type
        print(user_type)

        if user_type == "facilitator":
            queryset = Cluster.objects.none()
        elif user_type == "cluster_manager":
            queryset = queryset.filter(cluster_manager=entity_id)
        elif user_type == "report_super_admin":
            queryset = queryset.filter(office_level_admin=entity_id)
                # super_admin and head_office_admin see all
        else:
            pass
        
        if start_date and end_date:
            queryset = queryset.filter(created_at__date__range=[start_date, end_date])

        return queryset


# Self Help Group ViewSet
class SelfHelpGroupViewSet(ModelViewSet):

    queryset = SelfHelpGroup.objects.all().order_by('-updated_at')
    serializer_class = SelfHelpGroupSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['status', 'location', 'cluster', 'longitude', 'latitude', 'Zone', 'woreda', 'region']
    search_fields = ['group_name', 'location', 'facilitator']
    ordering_fields = ['group_name', 'total_members', 'created_at', 'updated_at']

    def get_queryset(self):
        queryset = SelfHelpGroup.objects.all().order_by('-updated_at')
        request = self.request

        # Collect filter params
        cluster = request.query_params.get('cluster')
        region = request.query_params.get('region')
        zone = request.query_params.get('zone')
        woreda = request.query_params.get('woreda')
        facilitator = request.query_params.get('facilitator')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')

        filters = Q()

        if cluster:
            filters &= Q(cluster__id=cluster)
        if region:
            filters &= Q(region__iexact=region)
        if zone:
            filters &= Q(Zone__iexact=zone)
        if woreda:
            filters &= Q(woreda__iexact=woreda)
        if facilitator:
            # Try as WEEMAEntities id first, then as CustomUser id
            # facilitator_entity = WEEMAEntities.objects.filter(Q(id=facilitator) | Q(user_id=facilitator)).first()
            # if facilitator_entity:
            filters &= Q(facilitator=facilitator)
        # else:
        #     return SelfHelpGroup.objects.none()
        if start_date and end_date:
            filters &= Q(created_at__range=[start_date, end_date])

        queryset = queryset.filter(filters)

        # User-based access control
        user = request.user

        if user.user_type == "super_admin" or user.user_type == "head_office_admin":
            return queryset
        
        print(user.id)
        entity = WEEMAEntities.objects.filter(user_id=user.id).first()
        if not entity:
            return SelfHelpGroup.objects.none()
        entity_id = entity.id
        print("entity", entity_id)
        user_type = entity.user.user_type
        print(user_type)

        if entity.user.user_type == "facilitator":
            queryset = queryset.filter(facilitator=entity_id)
        elif entity.user.user_type == "cluster_manager":
            queryset = queryset.filter(cluster__cluster_manager=entity_id)
        elif entity.user.user_type == "report_super_admin":
            queryset = queryset.filter(cluster__office_level_admin=entity_id)
        else:
            pass         

        return queryset
    
    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            self.perform_destroy(instance)
            return Response({"message": "Group deleted successfully."}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


# Member ViewSet
class MemberViewSet(ModelViewSet):
    queryset = Member.objects.all().order_by('-updated_at')
    serializer_class = MemberSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = [
        'gender',
        'marital_status',
        'religion',
        'is_other_shg_member_in_house',
        'is_responsible_for_children',
        'group',
        'hh_size',
        'group__cluster',
        'group__facilitator',
        'created_at',
    ]
    search_fields = ['first_name', 'last_name', 'name', 'hh_size', 'religion']
    ordering_fields = ['hh_size', 'created_at', 'updated_at']
    
    def get_queryset(self):
        queryset = Member.objects.all().order_by('-updated_at')
        profile_id = self.request.query_params.get('profile_id', None)
        search = self.request.query_params.get('search')
        request = self.request

        if search:
            queryset = queryset.annotate(
                full_name=Concat('first_name', V(' '), 'last_name')
            ).filter(
                Q(first_name__icontains=search) |
                Q(last_name__icontains=search) |
                Q(full_name__icontains=search)
            )

        cluster = request.query_params.get('cluster')
        group = request.query_params.get('group') or request.query_params.get('self_help_group')
        region = request.query_params.get('region')
        zone = request.query_params.get('zone')
        woreda = request.query_params.get('woreda')
        facilitator = request.query_params.get('facilitator')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')

        filters = Q()

        if cluster:
            filters &= Q(group__cluster__id=cluster)
        if group:
            filters &= Q(group__id=group)
        if region:
            filters &= Q(group__region__iexact=region)
        if zone:
            filters &= Q(group__Zone__iexact=zone)
        if woreda:
            filters &= Q(group__woreda__iexact=woreda)
        if facilitator:
            # facilitator_user_id = self.request.query_params.get('facilitator')
            # if facilitator_user_id:
            #     facilitator_entity = WEEMAEntities.objects.filter(user_id=facilitator_user_id).first()
            #     if facilitator_entity:
            #         facilitator_id = facilitator_entity.id
            filters &= Q(group__facilitator=facilitator)
        if start_date and end_date:
            filters &= Q(created_at__range=[start_date, end_date])
        elif start_date:
            filters &= Q(created_at__gte=start_date)
        elif end_date:
            filters &= Q(created_at__lte=end_date)

        queryset = queryset.filter(filters)
        user = self.request.user
        print(user.id)
        entity = WEEMAEntities.objects.filter(user_id=user.id).first()
        if not entity:
            return Member.objects.none()
        entity_id = entity.id
        print("entity", entity_id)
        user_type = entity.user.user_type
        print(user_type)
 
        if entity.user.user_type == "facilitator":
            queryset = queryset.filter(group__facilitator = entity_id)
        elif entity.user.user_type == "cluster_manager":
            queryset = queryset.filter(group__cluster__cluster_manager = entity_id)
        elif entity.user.user_type == "report_super_admin":
            queryset = queryset.filter(group__cluster__office_level_admin = entity_id)
        else:
            pass
            

        return queryset

    
class TransferGroupsAPIView(APIView):
    """
    Transfers all groups that are currently under a specified facilitator or cluster
    to a new target cluster.
    """
    
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['source_type', 'source_id', 'target_cluster_id'],
            properties={
                'source_type': openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description="Source type: either 'facilitator' or 'cluster'"
                ),
                'source_id': openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description="ID of the source facilitator or cluster"
                ),
                'target_cluster_id': openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description="ID of the target cluster to transfer groups to"
                )
            }
        ),
        responses={
            200: openapi.Response(
                description="Successfully transferred groups",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        "message": openapi.Schema(type=openapi.TYPE_STRING)
                    }
                )
            ),
            400: "Bad Request",
            404: "Not Found"
        }
    )
    def post(self, request):
        source_type = request.data.get("source_type")
        source_id = request.data.get("source_id")
        target_cluster_id = request.data.get("target_cluster_id")

        # Validate the source_type
        if source_type not in ["facilitator", "cluster"]:
            return Response(
                {"error": "Invalid source_type. Must be 'facilitator' or 'cluster'."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not source_id:
            return Response(
                {"error": "source_id is required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not target_cluster_id:
            return Response(
                {"error": "target_cluster_id is required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Validate that the target cluster exists
        try:
            target_cluster = Cluster.objects.get(id=target_cluster_id)
        except ObjectDoesNotExist:
            return Response(
                {"error": "Target cluster not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        # Query the groups to be transferred based on source_type
        if source_type == "cluster":
            groups_qs = SelfHelpGroup.objects.filter(cluster_id=source_id)
        else:  # source_type == "facilitator"
            groups_qs = SelfHelpGroup.objects.filter(facilitator_id=source_id)

        if groups_qs == None or not groups_qs.exists():
            return Response(
                {"error": "No groups found for the specified source."},
                status=status.HTTP_404_NOT_FOUND
            )

        # Count the groups to be transferred
        groups_count = groups_qs.count()

        # Update the groups: set their cluster to the target cluster and clear the facilitator
        groups_qs.update(cluster=target_cluster, facilitator=None)

        # Optionally, you might need to update any counters on the old or target clusters.
        # For example, you could recalculate total_groups or call your increment/decrement functions.

        return Response(
            {"message": f"Successfully transferred {groups_count} groups to cluster '{target_cluster.cluster_name}'."},
            status=status.HTTP_200_OK
        )


class GetListOfLocaton(APIView):
    def get(self, request):
        locations = (
            SelfHelpGroup.objects.exclude(location__isnull=True)
            .exclude(location="")
            .values_list('location', flat=True)
            .distinct()
        )
        return Response({"distinct_locations": list(locations)})


class PaginatedMemberViewSet(ModelViewSet):
    queryset = Member.objects.all().order_by('-updated_at')
    serializer_class = MemberSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = [
        # 'gender',
        'marital_status',
        'religion',
        'is_other_shg_member_in_house',
        'is_responsible_for_children',
        'group',
        'hh_size',
        'group__cluster',
        # 'group__facilitator'
    ]
    ordering_fields = ['hh_size', 'created_at', 'updated_at']
    pagination_class = CustomPageNumberPagination
    
    def get_queryset(self):
        queryset = Member.objects.all().order_by('-updated_at')
        search = self.request.query_params.get('search')
        profile_id = self.request.query_params.get('profile_id', None)
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        request = self.request
        facilitator = request.query_params.get('group__facilitator')

        # Search logic
        if search:
            queryset = queryset.annotate(
                full_name=Concat('first_name', V(' '), 'last_name')
            ).filter(
                Q(first_name__icontains=search) |
                Q(last_name__icontains=search) |
                Q(full_name__icontains=search)
            )

        if facilitator:
            # facilitator_user_id = self.request.query_params.get('group__facilitator')
            # if facilitator_user_id:
            #     facilitator_entity = WEEMAEntities.objects.filter(user_id=facilitator_user_id).first()
            #     if facilitator_entity:
            #         facilitator_id = facilitator_entity.id
            queryset = queryset.filter(group__facilitator=facilitator)
        if start_date and end_date:
            start_date_str = parse_date(start_date)
            end_date_str = parse_date(end_date)
            queryset = queryset.filter(created_at__range=[start_date_str, end_date_str])

        if profile_id:

            entity = WEEMAEntities.objects.filter(id=profile_id).first()
            if not entity:
                return Member.objects.none()
            else:
                if entity.user.user_type == "facilitator":
                    queryset = queryset.filter(group__facilitator = profile_id)
                elif entity.user.user_type == "cluster_manager":
                    queryset = queryset.filter(group__cluster__cluster_manager = profile_id)
                else:
                    pass
            

        return queryset

