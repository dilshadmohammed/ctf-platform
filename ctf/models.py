from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
import uuid

class Category(models.Model):
    name = models.CharField(max_length=50, unique=True)
    description = models.TextField(blank=True)
    
    def __str__(self):
        return self.name
    
    class Meta:
        verbose_name_plural = "Categories"

class Challenge(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField()
    category = models.ForeignKey(Category, on_delete=models.CASCADE)
    flag = models.CharField(max_length=200)
    score = models.IntegerField()
    hints = models.TextField(blank=True, help_text="One hint per line")
    requires_instance = models.BooleanField(default=False)
    instance_template = models.CharField(max_length=200, blank=True, 
                                       help_text="Docker image or template name")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.title} ({self.score} pts)"
    
    @property
    def solve_count(self):
        return self.solve_set.count()
    
    @property
    def hints_list(self):
        return [hint.strip() for hint in self.hints.split('\n') if hint.strip()]

class Solve(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    challenge = models.ForeignKey(Challenge, on_delete=models.CASCADE)
    solved_at = models.DateTimeField(auto_now_add=True)
    flag = models.CharField(max_length=200)
    
    class Meta:
        unique_together = ('user', 'challenge')
    
    def __str__(self):
        return f"{self.user.username} solved {self.challenge.title}"

class WrongFlag(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    challenge = models.ForeignKey(Challenge, on_delete=models.CASCADE)
    flag = models.CharField(max_length=200)
    submitted_at = models.DateTimeField(auto_now_add=True)


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    total_score = models.IntegerField(default=0)
    last_solve_time = models.DateTimeField(null=True, blank=True)
    
    def __str__(self):
        return f"{self.user.username} Profile"
    
    def update_score(self):
        total = 0
        solves = self.user.solve_set.all()
        for solve in solves:
            challenge = solve.challenge
            wrong_flags_count = WrongFlag.objects.filter(
                user=self.user, challenge=challenge
            ).count()
            penalty = wrong_flags_count * 0.05 * challenge.score
            total += max(challenge.score - penalty, 0)
        self.total_score = total
        last_solve = solves.order_by('-solved_at').first()
        self.last_solve_time = last_solve.solved_at if last_solve else None
        self.save()

class Instance(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    challenge = models.ForeignKey(Challenge, on_delete=models.CASCADE)
    instance_id = models.CharField(max_length=100, unique=True)
    instance_url = models.URLField()
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    is_active = models.BooleanField(default=True)
    
    class Meta:
        unique_together = ('user', 'challenge')
    
    def __str__(self):
        return f"Instance for {self.user.username} - {self.challenge.title}"