# Proxi Dynamic CVV PoC Backend

A proof-of-concept backend demonstrating Proxi's dynamic in-app CVV model with time-based CVV generation, replay protection, and secure tokenization.

## 🚨 SECURITY WARNING

**THIS IS A PROOF OF CONCEPT AND IS NOT PCI COMPLIANT**

- Do not use in production environments
- Do not store real PANs or sensitive data
- Security measures are simplified for demonstration
- See [Security Caveats](#security-caveats) for details

## 🚀 Quick Start

### Prerequisites

- Docker and Docker Compose
- Git
- curl or Postman for API testing

### 1. Clone and Setup

```bash
git clone <repository-url>
cd proxi-cvv-poc
```

### 2. Start the Application

```bash
# Build and start the application
docker compose up --build

# In another terminal, seed demo data
./scripts/seed_demo.sh
```

### 3. Test the API

Visit the interactive API documentation at: http://localhost:8000/docs

Or run the automated demo:
```bash
./scripts/demo_flow.sh
```

## 📋 Demo Credentials

- **Email**: demo@proxi.test
- **Password**: demo
- **Card Token**: 4111111111111111
- **PIN**: 1234

## 🔧 API Endpoints

### Authentication

#### POST /auth/login
Authenticate user and get JWT token.

**Request:**
```json
{
  "email": "demo@proxi.test",
  "password": "demo"
}
```

**Response:**
```json
{
  "access_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
  "expires_in": 3600,
  "token_type": "bearer"
}
```

### Card Management

#### GET /cards
Get user's tokenized cards (requires authentication).

**Response:**
```json
[
  {
    "id": 1,
    "token_pan": "4111111111111111",
    "expiry_mm_yy": "12/29",
    "status": "ACTIVE",
    "scope": "general",
    "created_at": "2025-01-27T10:00:00Z"
  }
]
```

#### POST /cards/{id}/rotate
Rotate token PAN (requires authentication).

**Response:**
```json
{
  "message": "Card rotated successfully",
  "new_token_pan": "4111111111111112",
  "note": "Old CVV windows are now invalid"
}
```

#### POST /cards/{id}/freeze
Freeze or unfreeze card (requires authentication).

**Request:**
```json
{
  "status": "FROZEN"
}
```

### CVV Generation

#### POST /cvv/request
Request current dynamic CVV for a card (requires authentication).

**Request:**
```json
{
  "card_id": 1,
  "pin": "1234"
}
```

**Response:**
```json
{
  "cvv": "123",
  "expires_at": "2025-01-27T15:20:00Z",
  "window_seconds": 60
}
```

### Detokenize (Processor Integration)

#### POST /detokenize
Mock processor endpoint for CVV validation (no authentication required).

**Request:**
```json
{
  "token_pan": "4111111111111111",
  "expiry_mm_yy": "12/29",
  "cvv": "123",
  "merchant_id": "M-TEST-1",
  "amount_cents": 1234
}
```

**Response (Approved):**
```json
{
  "approved": true,
  "auth_code": "P-APPROVED",
  "reason": null
}
```

**Response (Declined):**
```json
{
  "approved": false,
  "auth_code": null,
  "reason": "CVV_INVALID"
}
```

### Metrics

#### GET /metrics
Get basic transaction metrics.

**Response:**
```json
{
  "total_requests": 10,
  "approved_requests": 7,
  "declined_requests": 3,
  "success_rate": 70.0,
  "top_decline_reasons": [
    {"reason": "CVV_INVALID", "count": 2},
    {"reason": "REPLAY_DETECTED", "count": 1}
  ]
}
```

## 🎬 Demo Flow

The complete demo flow demonstrates:

1. **Login** - Authenticate and get JWT token
2. **Get Cards** - Retrieve user's tokenized cards
3. **Request CVV** - Generate dynamic CVV for current time window
4. **Detokenize (Approved)** - Validate CVV and approve transaction
5. **Replay Protection** - Attempt to reuse CVV (should fail)
6. **CVV Expiry** - Wait for CVV to expire and test again (should fail)

Run the demo:
```bash
./scripts/demo_flow.sh
```

## 🔗 Base44 Webapp Integration

To connect your Base44 webapp to this PoC backend:

1. **Update checkout endpoint** in your webapp to point to:
   ```
   http://localhost:8000/detokenize
   ```

2. **Modify request format** to match the detokenize API:
   ```javascript
   const response = await fetch('http://localhost:8000/detokenize', {
     method: 'POST',
     headers: { 'Content-Type': 'application/json' },
     body: JSON.stringify({
       token_pan: cardToken,
       expiry_mm_yy: expiryDate,
       cvv: cvvValue,
       merchant_id: 'YOUR_MERCHANT_ID',
       amount_cents: amountInCents
     })
   });
   ```

3. **Handle response** based on approval status:
   ```javascript
   const result = await response.json();
   if (result.approved) {
     // Process successful payment
     console.log('Auth Code:', result.auth_code);
   } else {
     // Handle declined payment
     console.log('Decline Reason:', result.reason);
   }
   ```

## 🧪 Testing

### Run Tests

```bash
# Run all tests
docker compose exec web pytest

# Run specific test file
docker compose exec web pytest tests/test_cvv.py

# Run with coverage
docker compose exec web pytest --cov=app tests/
```

### Test Coverage

The test suite covers:

- **Authentication**: Login, token validation, unauthorized access
- **CVV Generation**: Deterministic generation, time windows, rate limiting
- **CVV Validation**: Valid/invalid CVV, replay protection, expiry
- **Card Management**: CRUD operations, rotation, freeze/unfreeze
- **Integration**: Complete end-to-end flows

## 📊 Architecture

### Core Components

- **FastAPI**: Web framework with automatic OpenAPI documentation
- **SQLAlchemy**: ORM for database operations
- **Alembic**: Database migrations
- **JWT**: Stateless authentication
- **SQLite**: Lightweight database for PoC

### Database Schema

```sql
-- Users table for authentication
users (id, email, password_hash, created_at, updated_at)

-- Tokenized cards
cards (id, user_id, token_pan, expiry_mm_yy, status, scope, created_at, updated_at)

-- CVV time windows
cvv_windows (id, card_id, window_start, window_end, cvv_value_hash, used_flag, use_count, created_at)

-- Audit log for detokenize attempts
detokenize_logs (id, token_pan, cvv_trunc, merchant_id, amount_cents, result, reason, client_ip, timestamp, response_time_ms, cvv_window_id)
```

### CVV Generation Algorithm

1. **Time Window**: CVVs are valid for 60 seconds (configurable)
2. **Deterministic**: Same card + time window = same CVV
3. **Hashed Storage**: CVVs are hashed before database storage
4. **Replay Protection**: Each CVV can only be used once

## 🔧 Configuration

### Environment Variables

Create a `.env` file based on `.env.example`:

```bash
# Database
DATABASE_URL=sqlite:///./data/data.db

# Security (CHANGE IN PRODUCTION)
JWT_SECRET=your-jwt-secret-here
CVV_SECRET=your-cvv-secret-here

# CVV Window (seconds)
CVV_WINDOW_SECONDS=60

# Demo credentials
DEMO_USER_EMAIL=demo@proxi.test
DEMO_USER_PASS=demo
```

### Docker Configuration

The application runs in Docker with:

- **Port**: 8000 (mapped to host)
- **Volumes**: `./data` for SQLite persistence, `./logs` for log files
- **Health Check**: HTTP endpoint at `/health`

## 📈 Monitoring

### Logs

Structured JSON logs are written to stdout:

```json
{
  "timestamp": "2025-01-27T10:00:00Z",
  "level": "INFO",
  "message": "CVV generated for card 1, user 1",
  "service": "proxi-cvv-poc"
}
```

### Metrics

Basic metrics are available at `/metrics`:

- Total detokenize requests
- Approval/decline rates
- Top decline reasons
- Success rate percentage

## 🚨 Security Caveats

**This PoC implements basic security measures for demonstration only. Production implementations must include:**

### Authentication & Authorization
- [ ] **TODO**: Implement proper password hashing (bcrypt/Argon2)
- [ ] **TODO**: Add rate limiting with Redis
- [ ] **TODO**: Implement proper JWT key management
- [ ] **TODO**: Add API key authentication for processor integration

### CVV Security
- [ ] **TODO**: Use HSM for CVV generation and key management
- [ ] **TODO**: Implement proper key derivation (PBKDF2/scrypt)
- [ ] **TODO**: Add CVV encryption at rest
- [ ] **TODO**: Implement secure random number generation

### Data Protection
- [ ] **TODO**: Implement proper PAN tokenization (not demo tokens)
- [ ] **TODO**: Add field-level encryption for sensitive data
- [ ] **TODO**: Implement data retention policies
- [ ] **TODO**: Add audit logging with tamper protection

### Network Security
- [ ] **TODO**: Implement mutual TLS for processor communication
- [ ] **TODO**: Add request signing and validation
- [ ] **TODO**: Implement proper CORS policies
- [ ] **TODO**: Add IP whitelisting for processor endpoints

### Compliance
- [ ] **TODO**: Implement PCI DSS requirements
- [ ] **TODO**: Add data loss prevention (DLP)
- [ ] **TODO**: Implement proper key rotation
- [ ] **TODO**: Add compliance monitoring and alerting

## 🛠️ Development

### Local Development

```bash
# Install dependencies
pip install -r requirements.txt

# Set up environment
cp .env.example .env

# Run migrations
alembic upgrade head

# Start development server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Adding New Features

1. **Models**: Add to `app/models.py`
2. **Migrations**: Create with `alembic revision --autogenerate -m "description"`
3. **Routes**: Add to appropriate router in `app/routers/`
4. **Tests**: Add corresponding tests in `tests/`

### Code Style

```bash
# Format code
black app/ tests/

# Lint code
flake8 app/ tests/

# Type checking
mypy app/
```

## 📝 Postman Collection

Import the provided Postman collection (`postman/Proxi_CVV_PoC.json`) to test all endpoints with pre-configured requests.

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Ensure all tests pass
5. Submit a pull request

## 📄 License

This is a proof-of-concept for demonstration purposes. Not intended for production use.

## 🆘 Troubleshooting

### Common Issues

**Docker won't start:**
```bash
# Check if port 8000 is in use
netstat -an | grep 8000

# Use different port
docker compose up --build -p 8001:8000
```

**Database errors:**
```bash
# Reset database
docker compose down -v
docker compose up --build
./scripts/seed_demo.sh
```

**Tests failing:**
```bash
# Check test database
docker compose exec web ls -la *.db

# Run tests with verbose output
docker compose exec web pytest -v
```

### Support

For issues with this PoC, please check:

1. Docker is running and accessible
2. Port 8000 is not in use by another service
3. Environment variables are properly set
4. Database migrations have run successfully

---

**Remember: This is a proof-of-concept for demonstration purposes only. Do not use in production environments.**

