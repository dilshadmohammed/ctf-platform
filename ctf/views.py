from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, logout
from django.contrib import messages
from django.http import JsonResponse
from django.db.models import Sum, Count
from django.utils import timezone
from datetime import timedelta
import json
import uuid
import docker  # For Docker integration

from .models import Challenge, Category, Solve, UserProfile, Instance, WrongFlag
from .forms import CTFLoginForm, FlagSubmissionForm


def login_view(request):
    if request.user.is_authenticated:
        return redirect('ctf:challenges')
    
    if request.method == 'POST':
        form = CTFLoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            # Create or update user profile
            profile, created = UserProfile.objects.get_or_create(user=user)
            if not created:
                profile.update_score()
            return redirect('ctf:challenges')
    else:
        form = CTFLoginForm()
    
    return render(request, 'ctf/login.html', {'form': form})

def logout_view(request):
    logout(request)
    return redirect('ctf:login')

@login_required
def rules_view(request):
    rules_content = """
    <h3>CTF Rules & Guidelines</h3>
    <ul>
        <li>No sharing of flags or solutions with other participants</li>
        <li>No attacking the CTF infrastructure or other participants</li>
        <li>No brute forcing or automated attacks on the platform</li>
        <li>Collaboration is allowed within team boundaries (if applicable)</li>
        <li>Use of automated tools for solving challenges is permitted</li>
        <li>Be respectful to other participants and organizers</li>
        <li>Report any technical issues to the organizers immediately</li>
        <li>Instances have a 2-hour time limit and will auto-expire</li>
        <li>Scoring is based on challenge difficulty and solve time</li>
        <li>Have fun and learn something new!</li>
    </ul>
    """
    return render(request, 'ctf/rules.html', {'rules_content': rules_content})

@login_required
def challenges_view(request):
    categories = Category.objects.all()
    challenges = Challenge.objects.filter(is_active=True).select_related('category')
    solved_challenges = set(Solve.objects.filter(user=request.user).values_list('challenge_id', flat=True))
    wrong_flags = set(WrongFlag.objects.filter(user=request.user).values_list('challenge_id', flat=True))
    user_instances = {inst.challenge_id: inst for inst in Instance.objects.filter(
        user=request.user, is_active=True, expires_at__gt=timezone.now()
    )}
    
    challenges_data = []
    for challenge in challenges:
        wrong_count = WrongFlag.objects.filter(user=request.user, challenge=challenge).count()
        penalty = int(challenge.score * 0.05 * wrong_count)
        challenges_data.append({
            'id': challenge.id,
            'title': challenge.title,
            'description': challenge.description,
            'category': challenge.category.name,
            'score': challenge.score - penalty,
            'solve_count': challenge.solve_count,
            'hints': challenge.hints_list,
            'requires_instance': challenge.requires_instance,
            'is_solved': challenge.id in solved_challenges,
            'wrong_count': wrong_count,
            'instance_url': user_instances.get(challenge.id, {}).instance_url if challenge.id in user_instances else None,
        })
    
    return render(request, 'ctf/challenges.html', {
        'categories': categories,
        'challenges': challenges_data,
    })

@login_required
def submit_flag(request):
    if request.method == 'POST':
        challenge_id = request.POST.get('challenge_id')
        flag = request.POST.get('flag', '').strip()
        print(f"Received flag submission for challenge {challenge_id} with flag: {flag}")
        
        try:
            challenge = Challenge.objects.get(id=challenge_id, is_active=True)
            
            # Check if already solved
            if Solve.objects.filter(user=request.user, challenge=challenge).exists():
                return JsonResponse({'success': False, 'message': 'Already solved!'})
            
            # Check flag
            if flag == challenge.flag:
                # Create solve record
                Solve.objects.create(user=request.user, challenge=challenge, flag=flag)
                
                # Update user profile
                profile, created = UserProfile.objects.get_or_create(user=request.user)
                profile.update_score()
                
                return JsonResponse({
                    'success': True, 
                    'message': f'Correct!',
                    'new_score': profile.total_score
                })
            else:
                WrongFlag.objects.create(user=request.user, challenge=challenge, submitted_at=timezone.now(), flag=flag)
                return JsonResponse({'success': False, 'message': 'Incorrect flag. Try again!'})
                
        except Challenge.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'Challenge not found'})
    
    return JsonResponse({'success': False, 'message': 'Invalid request'})

@login_required
def start_instance(request):
    if request.method == 'POST':
        challenge_id = request.POST.get('challenge_id')
        try:
            challenge = Challenge.objects.get(id=challenge_id, is_active=True, requires_instance=True)
            
            # Remove expired instances for this user and challenge
            Instance.objects.filter(
                user=request.user,
                challenge=challenge,
            ).delete()

            
            instance_id = str(uuid.uuid4())[:8]
            expires_at = timezone.now() + timedelta(minutes=30)

            client = docker.from_env()
            container = client.containers.run(
                challenge.instance_template,
                detach=True,
                ports={'3000/tcp': None},
                name=f"ctf-{instance_id}",
            )

            container.reload()
            port_info = container.attrs['NetworkSettings']['Ports'].get('3000/tcp')
            print(f"Container {container.name} started with ID {container.id} on ports: {port_info}")
            if port_info and port_info[0]['HostPort']:
                host_port = port_info[0]['HostPort']
                instance_url = f"http://{request.get_host().split(':')[0]}:{host_port}"
            else:
                instance_url = None
            
            print(f"Instance URL: {instance_url}")
            
            instance = Instance.objects.create(
                user=request.user,
                challenge=challenge,
                instance_id=instance_id,
                instance_url=instance_url,
                expires_at=expires_at
            )
            
            return JsonResponse({
                'success': True, 
                'instance_url': instance.instance_url,
                'expires_at': instance.expires_at.isoformat()
            })
            
        except Challenge.DoesNotExist:
            print(f"Challenge with ID {challenge_id} does not exist.")
            return JsonResponse({'success': False, 'message': 'Challenge not found'})
        except Exception as e:
            print(f"Error starting instance: {e}")
            return JsonResponse({'success': False, 'message': str(e)})
    
    print("Invalid request method for starting instance")
    return JsonResponse({'success': False, 'message': 'Invalid request'})


@login_required
def restart_instance(request):
    if request.method == 'POST':
        challenge_id = request.POST.get('challenge_id')
        try:
            challenge = Challenge.objects.get(id=challenge_id, is_active=True, requires_instance=True)
            
            # Remove expired instances for this user and challenge
            Instance.objects.filter(
                user=request.user,
                challenge=challenge,
                is_active=True,
                expires_at__lte=timezone.now()
            ).delete()

            # Restart existing instance if it exists
            existing_instance = Instance.objects.filter(
                user=request.user, 
                challenge=challenge, 
                is_active=True,
                expires_at__gt=timezone.now()
            ).first()
            
            if existing_instance:
                client = docker.from_env()
                print(f"Killing existing instance: {existing_instance.instance_id}")
                try:
                    container = client.containers.get(f"ctf-{existing_instance.instance_id}")
                    if container.status == 'running':
                        container.kill()
                        container.remove()
                except docker.errors.NotFound:
                    print(f"Container ctf-{existing_instance.instance_id} not found, may already be killed.")

                print(f"Deleted old instance: {existing_instance.instance_id}")
                # Delete the old instance from DB
                existing_instance.delete()

                # Start a new instance
                instance_id = str(uuid.uuid4())[:8]
                expires_at = timezone.now() + timedelta(minutes=30)
                new_container = client.containers.run(
                    challenge.instance_template,
                    detach=True,
                    ports={'3000/tcp': None},
                    name=f"ctf-{instance_id}",
                )
                new_container.reload()
                port_info = new_container.attrs['NetworkSettings']['Ports'].get('3000/tcp')
                if port_info and port_info[0]['HostPort']:
                    host_port = port_info[0]['HostPort']
                    instance_url = f"http://{request.get_host().split(':')[0]}:{host_port}"
                else:
                    instance_url = None

                new_instance = Instance.objects.create(
                    user=request.user,
                    challenge=challenge,
                    instance_id=instance_id,
                    instance_url=instance_url,
                    expires_at=expires_at
                )

                

                return JsonResponse({
                    'success': True, 
                    'instance_url': new_instance.instance_url,
                    'expires_at': new_instance.expires_at.isoformat()
                })
            
            return JsonResponse({'success': False, 'message': 'No active instance found'})
        
        except Challenge.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'Challenge not found'})
        except Exception as e:
            return JsonResponse({'success': False, 'message': str(e)})
    
    return JsonResponse({'success': False, 'message': 'Invalid request'}) 

@login_required
def leaderboard_view(request):
    # Get top users with their scores and solve times
    profiles = UserProfile.objects.select_related('user').filter(
        total_score__gt=0
    ).order_by('-total_score', 'last_solve_time')
    
    # Prepare chart data (top 10 for the chart)
    chart_data = []
    for i, profile in enumerate(profiles[:10], 1):
        chart_data.append({
            'rank': i,
            'username': profile.user.username,
            'score': profile.total_score,
        })
    
    return render(request, 'ctf/leaderboard.html', {
        'profiles': profiles,
        'chart_data': json.dumps(chart_data),
    })