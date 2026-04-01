from typing import Any

from django.core.exceptions import ValidationError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import RegisterSerializer, UserSerializer
from .services import UserService


class RegisterView(APIView):  # type: ignore[misc]
    permission_classes: list[Any] = []  # Open access

    def post(self, request) -> Response:  # type: ignore[no-untyped-def]
        serializer = RegisterSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": {"code": "VALIDATION_FAILED", "message": serializer.errors}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = UserService.register(
                email=serializer.validated_data["email"],
                password=serializer.validated_data["password"],
                username=serializer.validated_data.get("username", ""),
            )
        except ValidationError as e:
            return Response(
                {"error": {"code": "VALIDATION_FAILED", "message": str(e.message)}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response({"data": UserSerializer(user).data}, status=status.HTTP_201_CREATED)
