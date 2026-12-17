from rest_framework.views import exception_handler
from rest_framework.response import Response
from django.db import DatabaseError

def handle(exc, context):
    result = exception_handler(exc, context)
    if result is not None:
        return result
    if isinstance(exc, DatabaseError):
        return Response({"detail":"Database operation failed. Refresh before retrying."},503)
    return Response({"detail":"Operation failed. Please try again."},500)
