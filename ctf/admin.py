from django.contrib import admin
from .models import Category, Challenge, Solve, UserProfile, Instance, WrongFlag

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'description')

@admin.register(Challenge)
class ChallengeAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'score', 'solve_count', 'is_active')
    list_filter = ('category', 'is_active', 'requires_instance')
    search_fields = ('title', 'description')
    readonly_fields = ('solve_count',)

@admin.register(Solve)
class SolveAdmin(admin.ModelAdmin):
    list_display = ('user', 'challenge', 'solved_at')
    list_filter = ('solved_at', 'challenge__category')
    search_fields = ('user__username', 'challenge__title')

@admin.register(WrongFlag)
class WrongFlagAdmin(admin.ModelAdmin):
    list_display = ('user', 'challenge', 'submitted_at')
    list_filter = ('submitted_at', 'challenge__category')
    search_fields = ('user__username', 'challenge__title')

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'total_score', 'last_solve_time')
    readonly_fields = ('total_score', 'last_solve_time')

@admin.register(Instance)
class InstanceAdmin(admin.ModelAdmin):
    list_display = ('user', 'challenge', 'instance_url', 'created_at', 'expires_at', 'is_active')
    list_filter = ('is_active', 'created_at', 'expires_at')