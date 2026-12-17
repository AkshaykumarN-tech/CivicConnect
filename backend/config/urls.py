from django.contrib import admin
from django.urls import path,include
from rest_framework.routers import SimpleRouter
from civic.accounts import Session
from civic.api import Cases,Feed,Files
from civic.management_api import Departments,Inbox,Analytics,Manage

router=SimpleRouter()
for name,cls in [("petitions",Cases),("feed",Feed),("media",Files)]:
    router.register(name,cls,basename=name)
urlpatterns=[path("admin/",admin.site.urls),path("api/",include(router.urls))]
for name,cls in [("session",Session),("departments",Departments),("inbox",Inbox),("analytics",Analytics),("manage",Manage)]:
    urlpatterns.append(path("api/"+name+"/",cls.as_view()))
