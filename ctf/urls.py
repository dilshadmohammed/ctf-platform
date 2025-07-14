from django.urls import path
from . import views

app_name = 'ctf'

urlpatterns = [
    path('', views.login_view, name='home'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('rules/', views.rules_view, name='rules'),
    path('challenges/', views.challenges_view, name='challenges'),
    path('leaderboard/', views.leaderboard_view, name='leaderboard'),
    path('submit-flag/', views.submit_flag, name='submit_flag'),
    path('start-instance/', views.start_instance, name='start_instance'),
    path('restart-instance/', views.restart_instance, name='restart_instance'),
]