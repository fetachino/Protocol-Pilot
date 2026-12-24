# AWS reference setup

These files show how ProtocolPilot maps to the AWS stack: S3, Lambda, ECS,
IAM, and CloudWatch. They are a reference starting point, not a deployed
environment. No account ids, passwords, or API keys live in this repo.

## Files

| File | Purpose |
| --- | --- |
| `s3-bucket-policy.json` | Bucket policy that denies plain HTTP and requires server-side encryption on uploads |
| `iam-task-role-policy.json` | Least-privilege role for the ECS task: S3 protocol files, CloudWatch logs, SSM parameters, and optional Bedrock invoke |
| `ecs-task-definition.json` | Fargate task with the API and event worker containers, SSM secret refs, and CloudWatch log groups |
| `cloudwatch-alarms.yml` | CloudFormation for 14-day log groups, error metric filters, and two alarms |
| `lambda_event_worker.py` | Lambda handler that logs queued audit events as JSON lines for CloudWatch |

## Steps

1. Build and push the backend image to ECR:
   `docker build -t protocolpilot-api ./backend`
   then tag and push it to your ECR repository.
2. Create an S3 bucket, apply `s3-bucket-policy.json`, and replace
   `<ACCOUNT_ID>`.
3. Create SSM SecureString parameters `protocolpilot/database_url` and
   `protocolpilot/redis_url` in your region. Do not put them in task env files.
4. Create the execution role and task role. Attach the policy from
   `iam-task-role-policy.json` to the task role.
5. Replace `<ACCOUNT_ID>` and `<REGION>` in `ecs-task-definition.json`, then
   register it with `aws ecs register-task-definition --cli-input-json file://infra/aws/ecs-task-definition.json`.
6. Create ECS services for the `api` and `worker` containers in a VPC with
   private subnets. Put an Application Load Balancer in front of API port 8000.
   The worker needs outbound access to PostgreSQL and Redis only.
7. Deploy `cloudwatch-alarms.yml` with CloudFormation. It creates log groups
   `/ecs/protocolpilot-api` and `/ecs/protocolpilot-worker`, error filters, and
   alarms.
8. Package `lambda_event_worker.py` as a small Lambda (or call it from an SQS
   trigger) to keep a second copy of audit events in CloudWatch Logs.

## Notes

- Setting `AWS_S3_BUCKET` turns on the real S3 storage adapter in
  `backend/app/storage.py`. The adapter uploads with AES256 encryption.
- Setting `LLM_PROVIDER=bedrock` turns on the optional Bedrock adapter. The
  offline deterministic extractor stays the default.
- The Fargate task volume is ephemeral. Use S3 for durable PDF storage.
- All demo data is synthetic. Do not upload real patient data.
