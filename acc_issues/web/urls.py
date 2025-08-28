"""URL configuration for web app."""

from django.urls import path
from acc_issues import views

urlpatterns = [
    path('auth/callback/', views.auth_callback, name='auth_callback'),
    path('report/generate/', views.generate_report, name='generate_report'),
]