# AWS Account Setup Guide (Step-by-Step)

**Goal**: Get AWS free tier account ready in 30 minutes
**Cost**: $0 (credit card required for verification only)
**Prerequisites**: Valid email, credit card (not charged), phone

---

## ✅ Step-by-Step Setup

### **Step 1: Create AWS Account (5 minutes)**

1. Go to **https://aws.amazon.com/free/**
2. Click "**Create a free account**" (top right)
3. Enter:
   - Email address
   - Password (strong: 12+ chars, uppercase, numbers, special)
   - AWS Account Name: `robot-orchestrator-dev`
   - Check **"I am a new AWS customer"**

4. Click "**Create AWS account**"
5. Verify email address (check inbox for verification email)

### **Step 2: Enter Billing Information (3 minutes)**

1. Continue wizard after email verification
2. **Contact information**:
   - Full name
   - Country: [Your country]
   - Address
   - City, State, Postal Code
   - Phone: [Your phone]

3. **Billing address**: Same as contact info
4. **Payment method**:
   - Credit/Debit card number
   - Expiry date
   - CVV
   - ⚠️ **Card will NOT be charged** (only verified)

5. Click "**Verify and add**"

### **Step 3: Verify Identity via Phone (3 minutes)**

AWS will send a verification code:

1. Choose **SMS** or **Voice call**
2. Enter your phone number
3. Receive 4-digit code
4. Enter code in verification box
5. Click "**Verify code**"

### **Step 4: Confirm Support Plan (1 minute)**

1. Select **"Basic support - Free"** (already selected)
2. Click "**Complete sign up**"
3. Wait 2-3 minutes for account activation
4. You should see: "**Your AWS account is ready!**"

✅ **AWS Account Created!**

---

## 🔐 Step 5: Enable Multi-Factor Authentication (5 minutes)

**Why**: Secure your account (required for production)

1. Sign in to **AWS Management Console**
2. Click on account name (top right) → **Account**
3. Left sidebar → **Security credentials**
4. Scroll to **"Multi-factor authentication (MFA)"**
5. Click "**Activate MFA**"

**Choose method**:
- **Authenticator app** (recommended): Google Authenticator, Authy
- **Security key**: Physical Yubikey
- **Virtual MFA device**: SMS (slower)

**Setup Authenticator**:
1. Install Google Authenticator on phone
2. Click "**Show secret key**" → scan QR code with app
3. Enter 6-digit code from app
4. Store backup codes in safe place

✅ **MFA Enabled!**

---

## 👤 Step 6: Create IAM User (10 minutes)

**Why**: Never use AWS root account for development (security risk)

1. Go to **AWS Console** → Search for **"IAM"**
2. Left sidebar → **Users**
3. Click "**Create user**"

**User details**:
- Username: `robot-dev`
- Check: "**Provide user access to the AWS Management Console**"
- Choose: "**I want to create an IAM user**"
- Click **Next**

**Permissions**:
1. Click "**Attach policies directly**"
2. Search and select:
   - ✅ `AmazonS3FullAccess`
   - ✅ `AmazonDynamoDBFullAccess`
   - ✅ `AWSAppRunnerFullAccess`
   - ✅ `AWSLambdaFullAccess`
   - ✅ `AmazonEC2ContainerRegistryFullAccess` (ECR)
   - ✅ `CloudWatchFullAccess`
   - ✅ `APIGatewayAdministrator`
   - ✅ `IAMFullAccess` (for creating roles)

3. Click **Next** → **Create user**

**Get Access Keys**:
1. Click on new user `robot-dev`
2. Tab: **Security credentials**
3. **Access keys** section → "**Create access key**"
4. Use case: "**Local code**"
5. Click "**Create access key**"
6. **IMPORTANT**: Download CSV or copy:
   - Access Key ID
   - Secret Access Key
   - ⚠️ **Save these securely** - you won't see them again

✅ **IAM User Created!**

---

## 💻 Step 7: Install AWS CLI (5 minutes)

### macOS
```bash
brew install awscli
aws --version  # Should show: aws-cli/2.x.x
```

### Linux (Ubuntu/Debian)
```bash
sudo apt-get update
sudo apt-get install awscli
aws --version
```

### Windows
```powershell
# Using Windows Package Manager
winget install Amazon.AWSCLI

# Or download installer:
# https://awscli.amazonaws.com/AWSCLIV2.msi
```

### Verify Installation
```bash
aws --version
aws configure --version
```

✅ **AWS CLI Installed!**

---

## 🔑 Step 8: Configure AWS Credentials (2 minutes)

**Store your IAM access keys**:

```bash
aws configure --profile robot-dev

# When prompted, enter:
# AWS Access Key ID: [Your Access Key ID from Step 6]
# AWS Secret Access Key: [Your Secret Access Key from Step 6]
# Default region name: us-east-1
# Default output format: json
```

**Verify credentials**:
```bash
aws sts get-caller-identity --profile robot-dev

# Should return:
# {
#     "UserId": "AIDA...",
#     "Account": "123456789012",
#     "Arn": "arn:aws:iam::123456789012:user/robot-dev"
# }
```

**Set as default** (optional):
```bash
export AWS_PROFILE=robot-dev
# Add to ~/.bashrc or ~/.zshrc to persist
```

✅ **Credentials Configured!**

---

## 🐳 Step 9: Set Up Docker (if not already done)

```bash
# macOS
brew install docker

# Linux
sudo apt-get install docker.io

# Verify
docker --version
docker run hello-world
```

✅ **Docker Ready!**

---

## ✅ Step 10: Verify Everything Works

```bash
# 1. Check AWS CLI
aws s3 ls --profile robot-dev
# Should return: (no output if no buckets yet)

# 2. Check Docker
docker --version

# 3. Check Terraform (we'll install if needed)
terraform version
# If not found: brew install terraform
```

✅ **Everything Ready!**

---

## 🚀 Quick Reference

### Daily Commands

```bash
# See your account info
aws sts get-caller-identity --profile robot-dev

# List S3 buckets
aws s3 ls --profile robot-dev

# List EC2 instances
aws ec2 describe-instances --profile robot-dev

# View costs (optional - go to AWS Console > Billing)
# https://console.aws.amazon.com/billing/

# Set profile as default for this session
export AWS_PROFILE=robot-dev
```

### Free Tier Limits (Important!)

```
λ Lambda:        1M invocations/month
S3:              5GB storage
DynamoDB:        25GB storage, 25 RCU/WCU
App Runner:      256MB RAM, 0.25 vCPU, 750 hours/month
ECR:             Unlimited free repositories
CloudWatch:      10 free custom metrics
API Gateway:     1M API calls/month
```

### Cost Alerts (Recommended)

1. Go to **AWS Console** → **Billing**
2. Left sidebar → **Billing preferences**
3. Check: "**Alert me using Amazon SNS**"
4. Set alerts:
   - $50/month
   - $75/month
   - $100/month

---

## ⚠️ Common Issues & Solutions

### Issue: "Access Denied" errors

**Solution**:
```bash
# Make sure using correct profile
aws s3 ls --profile robot-dev

# Or set default
export AWS_PROFILE=robot-dev

# Verify permissions
aws iam get-user --profile robot-dev
```

### Issue: "Invalid AWS Account ID"

**Solution**:
```bash
# Check your account ID
aws sts get-caller-identity --profile robot-dev

# Update any hardcoded account IDs in code/terraform
```

### Issue: "Credentials not found"

**Solution**:
```bash
# Check credentials file exists
cat ~/.aws/credentials

# Should show:
# [robot-dev]
# aws_access_key_id = AKIA...
# aws_secret_access_key = ...

# Reconfigure if missing
aws configure --profile robot-dev
```

### Issue: "Billed unexpectedly"

**Solution**:
```bash
# Check what you've been charged for
# AWS Console → Billing → Bills → Details

# Common causes:
# - S3 storage exceeded 5GB (pay per GB after)
# - DynamoDB on-demand pricing (use provisioned for free tier)
# - Compute instances running (stop them!)
# - Data transfer (keep in same region)

# Solution: Delete resources
aws s3 rm s3://bucket-name --recursive
aws dynamodb delete-table --table-name table-name
aws ec2 terminate-instances --instance-ids i-xxxxx
```

---

## 📊 Verify Free Tier Status

```bash
# AWS Console → Billing & Cost Management → Free Tier

# Or via AWS CLI (limited info):
aws ce get-cost-and-usage \
  --time-period Start=2026-05-01,End=2026-05-31 \
  --granularity MONTHLY \
  --metrics BlendedCost \
  --group-by Type=DIMENSION,Key=SERVICE \
  --profile robot-dev
```

---

## 🎯 Next Steps

1. ✅ AWS account created
2. ✅ IAM user with permissions
3. ✅ AWS CLI configured
4. ✅ Docker installed

**You're now ready for:**
- Building MCP servers locally (Days 1-2)
- Deploying to AWS (Days 3-5)

Go to: **AWS_AGENTCORE_ZERO_COST_ROADMAP.md** → Start Day 1

---

## 💡 Pro Tips

### Tip 1: Save Money
```bash
# Always check free tier usage
aws ce get-cost-and-usage ...  # Check costs regularly

# Use S3 intelligent tiering
aws s3api put-bucket-intelligent-tiering-configuration ...

# Archive old traces
aws s3api lifecycle put-bucket-lifecycle ...
```

### Tip 2: Secure Your Account
```bash
# Rotate access keys every 90 days
# 1. Create new access key
# 2. Update .aws/credentials
# 3. Delete old access key

# Enable CloudTrail (free logging)
aws cloudtrail create-trail --name robot-trail ...
```

### Tip 3: Monitoring
```bash
# Set up CloudWatch alarms for costs
aws cloudwatch put-metric-alarm \
  --alarm-name "high-bill" \
  --alarm-actions arn:aws:sns:...
```

---

**Status**: Ready for AWS AgentCore deployment! 🚀

Continue to: **AWS_AGENTCORE_ZERO_COST_ROADMAP.md** → **Day 1**
