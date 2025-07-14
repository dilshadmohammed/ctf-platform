import docker
from datetime import datetime, timedelta
from .models import Instance

def kill_expired_docker_instances(expiration_minutes=30):
    """
    Kills all running Docker containers that have been running longer than expiration_minutes.
    """
    client = docker.from_env()
    now = datetime.utcnow()
    print(f"Checking for containers older than {expiration_minutes} minutes...")
    for container in client.containers.list():
        started_at = container.attrs['State']['StartedAt']
        started_dt = datetime.strptime(started_at.split('.')[0], "%Y-%m-%dT%H:%M:%S")
        if now - started_dt > timedelta(minutes=expiration_minutes):
            container.kill()
            print(f"Killed container {container.name} (ID: {container.id})")

    # Remove expired instances from the database
    expired_instances = Instance.objects.filter(expires_at__lte=now, is_active=True)
    for instance in expired_instances:
        print(f"Removing expired instance: {instance.instance_id} for user {instance.user.username}")
        instance.delete()
