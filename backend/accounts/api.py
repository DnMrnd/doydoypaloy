from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework import serializers, status
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from rest_framework.generics import GenericAPIView, RetrieveUpdateAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from .models import AuditLog, StudentProfile, User


class IdentitySerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()

    def get_role(self, user) -> str:
        return User.Role.ADMIN if user.records_admin else user.role

    class Meta:
        model = User
        fields = ("id", "username", "role", "first_name", "last_name", "email")


class CredentialsSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)


class SessionSerializer(serializers.Serializer):
    token = serializers.CharField()
    user = IdentitySerializer()


class ProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    first_name = serializers.CharField(source="user.first_name", max_length=150)
    last_name = serializers.CharField(source="user.last_name", max_length=150)
    email = serializers.EmailField(source="user.email", max_length=254)
    active = serializers.BooleanField(source="user.is_active", read_only=True)
    year_level = serializers.IntegerField(min_value=1, max_value=10)

    class Meta:
        model = StudentProfile
        fields = ("username", "student_id", "first_name", "middle_name", "last_name", "email",
                  "contact_number", "program", "year_level", "department", "active")
        read_only_fields = ("student_id", "program", "year_level", "department")

    @transaction.atomic
    def update(self, instance, validated_data):
        user_fields = validated_data.pop("user", {})
        if user_fields:
            for key, value in user_fields.items():
                setattr(instance.user, key, value)
            instance.user.save(update_fields=tuple(user_fields))
        return super().update(instance, validated_data)


def check_password_strength(password, user):
    try:
        validate_password(password, user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError({"password": exc.messages}) from exc


class RegistrationSerializer(ProfileSerializer):
    username = serializers.CharField(max_length=150, validators=[User.username_validator])
    student_id = serializers.CharField(max_length=40)
    program = serializers.CharField(max_length=120)
    department = serializers.CharField(max_length=120)
    password = serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)

    class Meta(ProfileSerializer.Meta):
        fields = (*ProfileSerializer.Meta.fields, "password")
        read_only_fields = ()

    def create(self, validated_data):
        data = validated_data.pop("user")
        username = validated_data.pop("username")
        password = validated_data.pop("password")
        user = User(username=username, **data)
        check_password_strength(password, user)
        user.set_password(password)
        try:
            with transaction.atomic():
                user.save()
                return StudentProfile.objects.create(user=user, **validated_data)
        except IntegrityError as exc:
            raise serializers.ValidationError("This username or student ID is already registered.") from exc


class RegisterView(GenericAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "register"
    serializer_class = RegistrationSerializer

    @extend_schema(responses={201: IdentitySerializer})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(IdentitySerializer(serializer.save().user).data, status=status.HTTP_201_CREATED)


class LoginView(GenericAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"
    serializer_class = CredentialsSerializer

    @extend_schema(responses=SessionSerializer, examples=[OpenApiExample(
        "Sign in", value={"username": "student_demo", "password": "<password>"}, request_only=True,
    )])
    @transaction.atomic
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(request, **serializer.validated_data)
        if user is None:
            raise AuthenticationFailed("Invalid username or password.")
        user = User.objects.select_for_update().get(pk=user.pk)
        if not user.is_active or not user.check_password(serializer.validated_data["password"]):
            raise AuthenticationFailed("Invalid username or password.")
        Token.objects.filter(user=user).delete()
        token = Token.objects.create(user=user)
        return Response(SessionSerializer({"token": token.key, "user": user}).data)


class MeView(GenericAPIView):
    serializer_class = IdentitySerializer

    def get(self, request):
        return Response(self.get_serializer(request.user).data)


class LogoutView(GenericAPIView):
    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        request.auth.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)
    password = serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)


class ChangePasswordView(GenericAPIView):
    serializer_class = ChangePasswordSerializer

    @extend_schema(responses={204: None})
    @transaction.atomic
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.select_for_update().get(pk=request.user.pk)
        if not user.check_password(serializer.validated_data["current_password"]):
            raise serializers.ValidationError({"current_password": "Enter your current password."})
        password = serializer.validated_data["password"]
        check_password_strength(password, user)
        user.set_password(password)
        user.save(update_fields=("password",))
        Token.objects.filter(user=user).delete()
        AuditLog.objects.create(actor=user, action="password_changed", target=str(user.pk))
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProfileView(RetrieveUpdateAPIView):
    serializer_class = ProfileSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        if not self.request.user.student:
            raise PermissionDenied("Student access is required.")
        return get_object_or_404(StudentProfile.objects.select_related("user"), user=self.request.user)
