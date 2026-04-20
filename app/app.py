import boto3
import time
import threading
from flask import Flask, request
from prometheus_client import start_http_server, Gauge

app = Flask(__name__)

# AWS Clients
ec2 = boto3.client('ec2', region_name='ap-south-2')
sns = boto3.client('sns', region_name='ap-south-2')

# Prometheus Gauge
IDLE_INSTANCE_METRIC = Gauge('finops_idle_status', 'Status of idle instances (1=Idle, 0=Active)', ['instance_id'])

SNS_TOPIC_ARN = "arn:aws:sns:ap-south-2:078183419614:finops-alerts"
PROTECTED_INSTANCE_ID = 'i-043c9d528ff96659a' 

# ==========================================
# 1. WEBHOOK: Listens for Grafana Alert
# ==========================================
@app.route('/alert', methods=['POST'])
def handle_grafana_alert():
    data = request.json
    print(f"Received alert from Grafana: {data}")
    
    for alert in data.get('alerts', []):
        if alert.get('status') == 'firing':
            instance_id = alert['labels'].get('instance_id')
            
            if instance_id and instance_id != PROTECTED_INSTANCE_ID:
                print(f"Stopping idle instance: {instance_id}")
                try:
                    ec2.stop_instances(InstanceIds=[instance_id])
                    sns.publish(
                        TopicArn=SNS_TOPIC_ARN,
                        Subject="FinOps Alert: Instance Stopped",
                        Message=f"Instance {instance_id} was idle for 5+ minutes and has been stopped."
                    )
                except Exception as e:
                    print(f"Error stopping instance {instance_id}: {e}")
    return {"status": "received"}, 200

# ==========================================
# 2. SENSOR: Checks AWS and updates Prometheus
# ==========================================
def update_metrics_loop():
    while True:
        try:
            # --- TEMPORARY TEST: Ensure data is flowing ---
            response = ec2.describe_instances(Filters=[{'Name': 'instance-state-name', 'Values': ['running']}])
            for reservation in response.get('Reservations', []):
                for instance in reservation.get('Instances', []):
                    instance_id = instance['InstanceId']
                    
                    if instance_id == PROTECTED_INSTANCE_ID:
                        continue

                    # Logic: Check if instance has 'Status' = 'Active' tag
                    tags = {tag['Key']: tag['Value'] for tag in instance.get('Tags', [])}
                    is_active = tags.get('Status') == 'Active'
                    
                    # Set 1 if idle (not Active), 0 if active
                    status_value = 1 if not is_active else 0
                    IDLE_INSTANCE_METRIC.labels(instance_id=instance_id).set(status_value)
                    
        except Exception as e:
            print(f"Metrics update error: {e}")
            
        time.sleep(30) # Scrape interval

# ==========================================
# MAIN ENTRY POINT
# ==========================================
if __name__ == '__main__':
    # Start Prometheus metrics server
    start_http_server(8001, addr='0.0.0.0')
    print("Prometheus metrics server running on port 8001")
    
    # Start metrics sensor in background
    threading.Thread(target=update_metrics_loop, daemon=True).start()
    
    # Start Flask Webhook listener
    app.run(host='0.0.0.0', port=8000)
