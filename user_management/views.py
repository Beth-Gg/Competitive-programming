from rest_framework.viewsets import ModelViewSet
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from .models import CustomUser, WEEMAEntities
from .serializers import CustomUserSerializer, WEEMAEntitiesSerializer
from .mixins import ProfileUpdateMixin
from .pagination import CustomPageNumberPagination
from .permissions import GroupPermission
from .utils.cloudinary_helper import handle_multiple_uploads
from rest_framework.response import Response
from django.db.models.functions import Concat
from django.db.models import Value as V
from django.db.models import Q
from cluster_management.models import Cluster, SelfHelpGroup
from rest_framework import status




class CustomUserViewSet(ModelViewSet):
    user_permissions = {
        "create": [],
        "retrieve": [],
        "update": [],
        "destroy": [],
        "list": [],
        }
    queryset = CustomUser.objects.all()
    serializer_class = CustomUserSerializer
    permission_classes = [GroupPermission(allowed_groups=user_permissions, allow_unauthenticated = True)]
    # pagination_class = CustomPageNumberPagination
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['user_type', 'is_active', 'is_superuser']
    search_fields = ['username', 'email']
    ordering_fields = ['username', 'created_at', 'updated_at']

    def get_queryset(self):
        queryset = super().get_queryset()
        request = self.request
        user = request.user

        user_type_param = request.query_params.get('user_type')

        user = self.request.user
        print(user.id)

        entity = WEEMAEntities.objects.filter(user_id=user.id).first()
        if entity:
            entity_id = entity.id
            user_type = entity.user.user_type
            print("ola facil user type ", user_type, "facil ", user_type_param)

            if user_type != 'report_super_admin':
                return queryset

            if user_type == 'report_super_admin' and user_type_param == 'facilitator':
                queryset = queryset.filter(
                    user_type='facilitator',
                    weemaentities__report_super_admin=entity.id
                )
        return queryset
    
    def get_permissions(self):
        permissions = []
        for permission in self.permission_classes:
            if isinstance(permission, type):  # Check if the permission is a class type
                permissions.append(permission())
            else:
                permissions.append(permission)

        return permissions

class WEEMAEntitiesViewSet(ModelViewSet, ProfileUpdateMixin):
    user_permissions = {
        "create": [],
        "retrieve": [],
        "update": [],
        "destroy": [],
        "list": [],
        }
    queryset = WEEMAEntities.objects.all().order_by('-updated_at')
    serializer_class = WEEMAEntitiesSerializer
    # pagination_class = CustomPageNumberPagination
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['gender', 'verified', 'user__user_type']
    search_fields = ['phone_number', 'address', 'national_id']
    ordering_fields = ['date_of_birth', 'last_login', 'verification_date']
    
    def create(self, request, *args, **kwargs):
        
        profile_data = request.data.copy()
        
        if request.user.is_superuser:
            profile_data['verified'] = True
            profile_data['verification_note'] = "Created by super Admin"
        
        files_to_upload = {
            'profile_picture': request.FILES.get('profile_picture'),
        }
        uploaded_files = handle_multiple_uploads(files_to_upload)

        profile_data.update({key: value for key, value in uploaded_files.items() if value is not None})

        
        serializer = self.get_serializer(data=profile_data)
        serializer.is_valid(raise_exception=True)
        profile = serializer.save()  
        response = WEEMAEntitiesSerializer(profile).data

        return Response(response)
    
    def update(self, request, *args, **kwargs):
        instance = self.get_object()  
        
        return self.update_profile(
            request=request,
            instance=instance,
            user_serializer_class=CustomUserSerializer,
            profile_serializer_class=WEEMAEntitiesSerializer,
            user_attr='user',
            file_fields=['profile_picture'],  
        )

    def get_permissions(self):
        permissions = []

        for permission in self.permission_classes:
            if isinstance(permission, type):  # Check if the permission is a class type
                permissions.append(permission())
            else:
                permissions.append(permission)
        return permissions
    
    def get_queryset(self):
        queryset = super().get_queryset()
        request = self.request
        user = request.user

        user_type_param = request.query_params.get('user__user_type')

        user = self.request.user
        print(user.id)

        entity = WEEMAEntities.objects.filter(user_id=user.id).first()
        if entity:
            entity_id = entity.id
            user_type = entity.user.user_type
            print("ola facil user type ", user_type, "facil ", user_type_param)

            if user_type != 'report_super_admin':
                return queryset

            if user_type == 'report_super_admin' and user_type_param == 'facilitator':
                queryset = queryset.filter(
                    user__user_type='facilitator',
                    report_super_admin=entity.id
                )
        return queryset
    

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        user_type = instance.user.user_type

        # Check for facilitator
        if user_type == 'facilitator':
            group_count = SelfHelpGroup.objects.filter(facilitator=instance).count()
            if group_count > 0:
                return Response(
                    {
                        "error_code": "FACILITATOR_HAS_GROUPS",
                        "detail": "Cannot delete facilitator: there are groups assigned to this facilitator.",
                        "groups_count": group_count
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

        # Check for cluster manager
        if user_type == 'cluster_manager':
            clusters = Cluster.objects.filter(cluster_manager=instance)
            clusters_with_groups = clusters.filter(groups__isnull=False).distinct()
            if clusters_with_groups.exists():
                cluster_names = list(clusters_with_groups.values_list('cluster_name', flat=True))
                return Response(
                    {
                        "error_code": "CLUSTER_MANAGER_HAS_GROUPS",
                        "detail": "Cannot delete cluster manager: there are clusters with groups assigned to this manager.",
                        "clusters_with_groups": cluster_names
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

        return super().destroy(request, *args, **kwargs)
   
        
