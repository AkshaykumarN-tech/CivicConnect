from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User,OfficerProfile,Department,AuditLog

admin.site.register(User,UserAdmin)
admin.site.register(OfficerProfile)
admin.site.register(Department)

@admin.register(AuditLog)
class AuditAdmin(admin.ModelAdmin):
    list_display=("created","actor","action","petition")
    def has_add_permission(self,request):
        return False
    def has_change_permission(self,request,obj=None):
        return False
    def has_delete_permission(self,request,obj=None):
        return False
