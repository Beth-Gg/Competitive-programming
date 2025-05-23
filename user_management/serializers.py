# from rest_framework import serializers
# from django.contrib.auth.models import Group
# from .models import CustomUser, WEEMAEntities
# from django.db import transaction

# class CustomUserSerializer(serializers.ModelSerializer):
#     gender = serializers.SerializerMethodField()

#     class Meta:
#         model = CustomUser
#         fields = [
#             'id',
#             'username',
#             'first_name',
#             'last_name',
#             'email',
#             'password',
#             'user_type',
#             'can_download_report',
#             'gender'
#         ]
#         extra_kwargs = {
#             'password': {'write_only': True}
#         }

#     def get_gender(self, obj):
#         try:
#             return obj.weemaentities.gender
#         except WEEMAEntities.DoesNotExist:
#             return None

#     def create(self, validated_data):
#         user_type = validated_data.get('user_type')
#         user = CustomUser(**validated_data)
#         user.set_password(validated_data['password'])
#         if user_type == 'super_admin':
#             user.is_superuser = True
#         user.save()

#         if user_type:
#             group_name = None
#             match user_type:
#                 case 'facilitator':
#                     group_name = 'Facilitator'
#                 case 'cluster_manager':
#                     group_name = 'ClusterManager'
#                 case 'shg_lead':
#                     group_name = 'SHGLead'
#                 case 'report_super_admin':
#                     group_name = 'ReportSuperAdmin'
#                 case _:
#                     group_name = None

#             if group_name:
#                 group, created = Group.objects.get_or_create(name=group_name)
#                 user.groups.add(group)

#         return user

#     def update(self, instance, validated_data):
#         for attr, value in validated_data.items():
#             if attr == 'password':
#                 instance.set_password(value)
#             else:
#                 setattr(instance, attr, value)
#         instance.save()
#         return instance

# class WEEMAEntitiesSerializer(serializers.ModelSerializer):
#     user = CustomUserSerializer()
#     # report_super_admin = serializers.CharField(required=False, allow_null=True)
#     # report_super_admin = serializers.SerializerMethodField()  # <-- Change this line


#     class Meta:
#         model = WEEMAEntities
#         fields = [
#             'id',
#             'user',
#             'date_of_birth',
#             'phone_number',
#             'gender',
#             'address',
#             'national_id',
#             'profile_picture',
#             'last_login',
#             'verification_note',
#             'verified',
#             'verification_date',
#             'report_super_admin'
#         ]
#     def get_report_super_admin(self, obj):
#         if obj.report_super_admin and obj.report_super_admin.user:
#             first = obj.report_super_admin.user.first_name or ""
#             last = obj.report_super_admin.user.last_name or ""
#             name = f"{first} {last}".strip()
#             return name if name else obj.report_super_admin.user.username
#         return None

#     def create(self, validated_data):
#         user_data = validated_data.pop('user')
#         report_super_admin = validated_data.pop('report_super_admin', None)

#             # Convert CustomUser id to WEEMAEntities instance if needed
#         if report_super_admin and isinstance(report_super_admin, str):
#             custom_user = CustomUser.objects.filter(id=report_super_admin).first()
#             if custom_user:
#                 report_super_admin = WEEMAEntities.objects.filter(user=custom_user).first()
#         else:
#             report_super_admin = None
  
#         try:
#             with transaction.atomic():
#                 user_data['is_active'] = True
#                 user = CustomUserSerializer.create(CustomUserSerializer(), validated_data=user_data)
#                 weema_entity = WEEMAEntities.objects.create(user=user, **validated_data)
#                 if report_super_admin:
#                     print("office_admin for facil", report_super_admin)
#                     weema_entity.report_super_admin = report_super_admin
#                     weema_entity.save()
#         except Exception as e:
#             raise serializers.ValidationError({"error": str(e)})
#         return weema_entity
    
#     def update(self, instance, validated_data):
#         user_data = validated_data.pop('user', None)
#         report_super_admin = validated_data.pop('report_super_admin', None)

#         # Convert CustomUser id to WEEMAEntities instance if needed
#         if report_super_admin and isinstance(report_super_admin, str):
#             custom_user = CustomUser.objects.filter(id=report_super_admin).first()
#             if custom_user:
#                 report_super_admin = WEEMAEntities.objects.filter(user=custom_user).first()
#             else:
#                 report_super_admin = None

#         # Update user if needed
#         if user_data:
#             CustomUserSerializer().update(instance.user, user_data)

#         # Update other fields
#         for attr, value in validated_data.items():
#             setattr(instance, attr, value)

#         # Set report_super_admin if provided
#         if report_super_admin is not None:
#             instance.report_super_admin = report_super_admin

#         instance.save()
#         return instance

# class ChangePasswordSerializer(serializers.Serializer):
#     old_password = serializers.CharField(required=True)
#     new_password = serializers.CharField(required=True)
#     confirm_password = serializers.CharField(required=True)

#     def validate(self, data):
#         if data['new_password'] != data['confirm_password']:
#             raise serializers.ValidationError({"confirm_password": "New password and confirm password do not match."})
#         return data

from rest_framework import serializers
from django.contrib.auth.models import Group
from .models import CustomUser, WEEMAEntities
from django.db import transaction

class CustomUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser
        fields = [
            'id',
            'username',
            'first_name',
            'last_name',
            'email',
            'password',
            'user_type',
            'can_download_report'
        ]
        extra_kwargs = {
            'password': {'write_only': True}
        }

    def create(self, validated_data):
        user_type = validated_data.get('user_type')
        user = CustomUser(**validated_data)
        user.set_password(validated_data['password'])
        if user_type == 'super_admin':
            user.is_superuser = True
        user.save()

        if user_type:
            group_name = None
            match user_type:
                case 'facilitator':
                    group_name = 'Facilitator'
                case 'cluster_manager':
                    group_name = 'ClusterManager'
                case 'shg_lead':
                    group_name = 'SHGLead'
                case 'report_super_admin':
                    group_name = 'ReportSuperAdmin'
                case _:
                    group_name = None

            if group_name:
                group, created = Group.objects.get_or_create(name=group_name)
                user.groups.add(group)

        return user

    def update(self, instance, validated_data):
        for attr, value in validated_data.items():
            if attr == 'password':
                instance.set_password(value)
            else:
                setattr(instance, attr, value)
        instance.save()
        return instance

class WEEMAEntitiesSerializer(serializers.ModelSerializer):
    user = CustomUserSerializer()

    class Meta:
        model = WEEMAEntities
        fields = [
            'id',
            'user',
            'date_of_birth',
            'phone_number',
            'gender',
            'address',
            'national_id',
            'profile_picture',
            'last_login',
            'verification_note',
            'verified',
            'verification_date',
            'report_super_admin'
        ]

    def create(self, validated_data):
        user_data = validated_data.pop('user')

        try:
            with transaction.atomic():
                user_data['is_active'] = True 
                user = CustomUserSerializer.create(CustomUserSerializer(), validated_data=user_data)

                weema_entity = WEEMAEntities.objects.create(user=user, **validated_data)
        except Exception as e:
            raise serializers.ValidationError({"error": str(e)})
        return weema_entity