# System Architecture

## Overview

The AI-Driven Document-to-Database Automation System is a comprehensive document processing platform that converts unstructured documents into structured, validated database records using OCR, NLP, and machine learning.

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                         Client Layer                             │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │ Web Dashboard│  │  Mobile App  │  │  External    │         │
│  │   (React)    │  │              │  │  Systems     │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
└─────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                        API Gateway                               │
│                    (FastAPI / REST API)                          │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  Authentication  │  Rate Limiting  │  Request Validation │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Processing Pipeline                           │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │                                                            │  │
│  │   1. Document Upload & Storage                            │  │
│  │      - File validation                                    │  │
│  │      - Format detection                                   │  │
│  │      - Cloud storage (S3/local)                           │  │
│  │                                                            │  │
│  │   2. Image Preprocessing                                  │  │
│  │      - Deskewing                                          │  │
│  │      - Noise reduction                                    │  │
│  │      - Contrast enhancement                               │  │
│  │      - Border removal                                     │  │
│  │                                                            │  │
│  │   3. OCR Engine (Multi-Engine)                            │  │
│  │      ┌─────────────┐  ┌─────────────┐  ┌─────────────┐ │  │
│  │      │  Tesseract  │  │   EasyOCR   │  │ Transformer │ │  │
│  │      └─────────────┘  └─────────────┘  └─────────────┘ │  │
│  │      - Ensemble approach                                │  │
│  │      - Confidence-based selection                       │  │
│  │      - Fallback mechanism                               │  │
│  │                                                            │  │
│  │   4. Layout & Table Detection                             │  │
│  │      - Document structure analysis                        │  │
│  │      - Table extraction (Camelot, Tabula)                │  │
│  │      - Region segmentation                                │  │
│  │                                                            │  │
│  │   5. Data Extraction (NLP/NER)                            │  │
│  │      ┌─────────────┐  ┌─────────────┐  ┌─────────────┐ │  │
│  │      │    spaCy    │  │ Transformers│  │    Regex    │ │  │
│  │      │     NER     │  │     NER     │  │   Patterns  │ │  │
│  │      └─────────────┘  └─────────────┘  └─────────────┘ │  │
│  │      - Invoice number, dates, amounts                   │  │
│  │      - Vendor/customer information                      │  │
│  │      - Line items extraction                            │  │
│  │      - Contact details                                  │  │
│  │                                                            │  │
│  │   6. Data Validation                                      │  │
│  │      - Business rules engine                              │  │
│  │      - Format validation (dates, currency)                │  │
│  │      - Consistency checks (subtotal + tax = total)        │  │
│  │      - Duplicate detection                                │  │
│  │      - Anomaly detection                                  │  │
│  │      - Vendor verification                                │  │
│  │                                                            │  │
│  │   7. Database Storage (ETL)                               │  │
│  │      - Transform to structured format                     │  │
│  │      - Load to databases                                  │  │
│  │      - Audit trail creation                               │  │
│  │                                                            │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Data Storage Layer                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │  PostgreSQL  │  │   MongoDB    │  │    Redis     │         │
│  │              │  │              │  │              │         │
│  │ Structured   │  │  Documents   │  │   Cache &    │         │
│  │   Records    │  │   & Logs     │  │   Queue      │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
└─────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Integration Layer                             │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │  Webhooks    │  │  ERP/CRM     │  │  Analytics   │         │
│  │  Callbacks   │  │  Integration │  │  Dashboard   │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
└─────────────────────────────────────────────────────────────────┘
```

## Component Details

### 1. Frontend Dashboard (React + TypeScript)

**Purpose:** User interface for document upload, review, and management.

**Key Features:**
- Drag-and-drop document upload
- Real-time processing status
- Document review interface with inline editing
- Approval/rejection workflow
- Analytics dashboard with charts
- Search and filter capabilities

**Technology Stack:**
- React 18
- TypeScript
- TailwindCSS
- React Query (data fetching)
- React Router (navigation)
- Recharts (visualization)

---

### 2. API Gateway (FastAPI)

**Purpose:** REST API for all system interactions.

**Endpoints:**
- `/documents/upload` - Single document upload
- `/documents/batch` - Batch upload
- `/documents/{id}` - CRUD operations
- `/documents/{id}/approve` - Approval workflow
- `/analytics/summary` - Analytics data

**Features:**
- OpenAPI/Swagger documentation
- Request validation
- Error handling
- CORS support
- Rate limiting
- Authentication/Authorization

---

### 3. Document Processing Pipeline

#### 3.1 Image Preprocessing

**Class:** `ImageProcessor`

**Functions:**
- `deskew()` - Correct skewed scans
- `denoise()` - Remove noise (bilateral, gaussian, median filters)
- `enhance_contrast()` - CLAHE, histogram equalization
- `remove_borders()` - Remove black borders from scans
- `binarize()` - Convert to black & white (Otsu, adaptive, Sauvola)
- `remove_shadows()` - Shadow removal
- `sharpen()` - Sharpen for better OCR
- `resize_for_ocr()` - Optimal sizing

**Algorithms Used:**
- OpenCV for image manipulation
- Scikit-image for advanced filters
- Morphological operations for cleanup

#### 3.2 OCR Engine

**Class:** `OCRManager`

**Supported Engines:**
1. **Tesseract OCR**
   - Free, open-source
   - Good for printed text
   - Fast processing
   - 100+ languages

2. **EasyOCR**
   - Deep learning-based
   - Better accuracy on varied fonts
   - 80+ languages
   - GPU acceleration support

3. **Transformer OCR (TrOCR)**
   - State-of-the-art accuracy
   - Microsoft TrOCR model
   - Excellent for handwriting
   - GPU recommended

**Features:**
- Multi-engine support with automatic fallback
- Confidence-based engine selection
- Ensemble mode (combine multiple engines)
- Bounding box detection
- Region-based extraction

#### 3.3 Table Extraction

**Class:** `TableExtractor`

**Methods:**
1. **Camelot** - Best for PDFs with clear borders
2. **Tabula** - Good for stream tables
3. **pdfplumber** - Versatile PDF table extraction
4. **OpenCV** - Image-based table detection

**Output:**
- Structured table data as JSON
- Cell-by-cell extraction
- Row/column identification
- Merge cell handling

#### 3.4 NLP & Data Extraction

**Class:** `NERExtractor`

**Components:**

1. **spaCy NER**
   - Pre-trained models
   - Entity types: PERSON, ORG, MONEY, DATE, GPE
   - Fast inference

2. **Transformer NER**
   - BERT-based models
   - Custom fine-tuning support
   - Higher accuracy

3. **Rule-Based Extraction**
   - Regex patterns for:
     - Invoice numbers: `INV-\d{6}`
     - Dates: Various formats
     - Currency: `$1,234.56`
     - Phone: `(555) 123-4567`
     - Email: Standard email regex
     - Tax IDs: Country-specific patterns

**Extracted Fields:**
- Invoice number, PO number
- Dates (invoice, due, ship)
- Vendor name, address, tax ID
- Customer name, address
- Email, phone
- Subtotal, tax, total, currency
- Line items (description, quantity, price)

#### 3.5 Data Validation

**Class:** `DocumentValidator`

**Validation Rules:**

1. **Required Fields Check**
   - Configurable per document type
   - Missing field detection

2. **Format Validation**
   - Date format validation
   - Currency format validation
   - Email/phone format validation
   - Invoice number pattern matching

3. **Business Logic Validation**
   - `subtotal + tax = total` check
   - Date reasonableness (not in far future/past)
   - Due date after invoice date
   - Amount within reasonable range

4. **Duplicate Detection**
   - Same invoice number check
   - Similar vendor + amount + date
   - Fuzzy matching for content similarity

5. **Anomaly Detection**
   - Unusually high/low amounts
   - Weekend dates (flags, doesn't reject)
   - Unusual tax rates
   - Statistical outliers

**Output:**
```typescript
{
  is_valid: boolean,
  errors: [{ field, message, type: "error" }],
  warnings: [{ field, message, type: "warning" }],
  suggestions: [{ field, suggested_value, reason }]
}
```

#### 3.6 ETL Pipeline

**Class:** `DocumentProcessingPipeline`

**Workflow:**
1. Load document
2. Preprocess image
3. Perform OCR
4. Extract tables
5. Extract data (NER + rules)
6. Validate data
7. Check duplicates
8. Detect anomalies
9. Store results
10. Trigger webhooks

**Features:**
- Stage-by-stage processing
- Error recovery per stage
- Detailed logging
- Performance metrics
- Batch processing support

---

### 4. Data Storage Layer

#### 4.1 PostgreSQL (Relational)

**Tables:**
- `documents` - Document metadata
- `extractions` - Extracted structured data
- `users` - User accounts
- `vendors` - Verified vendor database
- `audit_logs` - All changes tracked

**Purpose:**
- Structured data storage
- Relational queries
- Transaction support
- Data integrity

#### 4.2 MongoDB (NoSQL)

**Collections:**
- `documents` - Full processing results
- `batches` - Batch processing records
- `raw_documents` - Original files metadata

**Purpose:**
- Flexible schema
- Nested data (line items, entities)
- Fast writes
- Horizontal scaling

#### 4.3 Redis (Cache & Queue)

**Use Cases:**
- Session storage
- API response caching
- Celery task queue
- Rate limiting data
- Real-time analytics

---

### 5. Integration Layer

#### 5.1 Webhooks

**Events:**
- `document.uploaded`
- `document.completed`
- `document.failed`
- `document.review_required`

**Payload:**
```json
{
  "event": "document.completed",
  "document_id": "uuid",
  "status": "completed",
  "data": {...},
  "timestamp": "ISO8601"
}
```

#### 5.2 ERP/Accounting Integration

**Supported Systems:**
- QuickBooks
- Xero
- SAP
- Custom REST APIs

**Operations:**
- Push invoices to ERP
- Sync vendor data
- Update payment status

---

## Data Flow

### Single Document Processing

```
User Upload → API Gateway → Validation → File Storage
                                              ↓
                                    Async Processing Queue
                                              ↓
                                    Processing Pipeline
                                              ↓
    ┌─────────────────────────────────────────┴─────────────────────────────────┐
    │                                                                            │
Preprocessing → OCR → Table Extraction → Data Extraction → Validation → Storage
                                                                            ↓
                                                                      Webhooks
```

### Batch Processing

```
Multiple Files → API Gateway → Batch Queue
                                    ↓
                          Parallel Processing
                                    ↓
                        ┌───────────┼───────────┐
                        │           │           │
                    Worker 1    Worker 2    Worker 3
                        │           │           │
                        └───────────┼───────────┘
                                    ↓
                            Results Aggregation
                                    ↓
                            Database Storage
```

---

## Scalability

### Horizontal Scaling

1. **Multiple Backend Instances**
   - Load balancer (Nginx/HAProxy)
   - Stateless API design
   - Shared Redis cache

2. **Distributed Processing**
   - Celery worker pool
   - Message queue (RabbitMQ/Redis)
   - Auto-scaling based on queue depth

3. **Database Scaling**
   - PostgreSQL: Read replicas
   - MongoDB: Sharding
   - Redis: Cluster mode

### Vertical Scaling

- GPU acceleration for OCR/NER
- More CPU cores for parallel processing
- Increased RAM for caching

---

## Performance Optimizations

1. **Caching Strategy**
   - Redis for API responses
   - Model caching (OCR, NER)
   - Preprocessed image caching

2. **Async Processing**
   - Background tasks for heavy operations
   - Non-blocking I/O (FastAPI async)
   - Parallel OCR on multi-page documents

3. **Database Indexing**
   - Index on document_id, invoice_number
   - Composite indexes for queries
   - Full-text search indexes

4. **Image Optimization**
   - Resize before OCR
   - Format conversion (JPEG for photos, PNG for text)
   - Lazy loading in UI

---

## Security

### Authentication & Authorization

- JWT tokens
- Role-based access control (RBAC)
- API key authentication for integrations

### Data Security

- Encryption at rest (database)
- Encryption in transit (HTTPS/TLS)
- Secure file upload validation
- Input sanitization

### Privacy

- PII detection and masking
- GDPR compliance features
- Data retention policies
- Audit logs for all access

---

## Monitoring & Observability

### Metrics

- Processing time per document
- OCR accuracy rate
- Validation pass/fail rate
- API response times
- Error rates

### Logging

- Structured logging (JSON)
- Log levels: DEBUG, INFO, WARNING, ERROR
- Centralized logging (ELK stack compatible)
- Request/response logging

### Alerting

- Failed document processing
- High error rates
- Performance degradation
- Database connection issues

---

## Deployment Architecture

### Development

```
Local Machine
├── Backend (Docker)
├── Frontend (Docker)
├── PostgreSQL (Docker)
├── MongoDB (Docker)
└── Redis (Docker)
```

### Production

```
Cloud Infrastructure (AWS/GCP/Azure)
├── Load Balancer (ALB/NLB)
├── Backend Services (ECS/EKS/K8s)
│   ├── API Server (3+ instances)
│   ├── Worker Pool (Auto-scaling)
│   └── Scheduler (Cron jobs)
├── Frontend (S3 + CloudFront / CDN)
├── Databases
│   ├── RDS PostgreSQL (Multi-AZ)
│   ├── MongoDB Atlas / DocumentDB
│   └── ElastiCache Redis (Cluster)
├── Storage
│   ├── S3 (Document storage)
│   └── EBS (Temporary storage)
└── Monitoring
    ├── CloudWatch / Prometheus
    └── Sentry (Error tracking)
```

---

## Technology Stack Summary

| Layer | Technology |
|-------|------------|
| **Frontend** | React, TypeScript, TailwindCSS |
| **API** | FastAPI, Python 3.11+ |
| **OCR** | Tesseract, EasyOCR, TrOCR |
| **NLP** | spaCy, HuggingFace Transformers |
| **Image Processing** | OpenCV, Scikit-image |
| **Table Extraction** | Camelot, Tabula, pdfplumber |
| **Databases** | PostgreSQL, MongoDB, Redis |
| **Queue** | Celery, Redis |
| **Deployment** | Docker, Docker Compose, Kubernetes |
| **Monitoring** | Prometheus, Grafana, Sentry |
| **CI/CD** | GitHub Actions, GitLab CI |

---

## Future Enhancements

1. **Advanced ML Models**
   - Custom trained models for specific document types
   - Multi-modal transformers (LayoutLM, Donut)
   - Active learning for model improvement

2. **Real-time Processing**
   - WebSocket support for live updates
   - Streaming OCR results

3. **Mobile App**
   - iOS/Android app
   - Camera capture with on-device preprocessing
   - Offline mode

4. **Advanced Analytics**
   - Spend analysis
   - Vendor analytics
   - Fraud detection
   - Predictive insights

5. **Blockchain Integration**
   - Immutable audit trails
   - Smart contracts for approvals
   - Distributed storage (IPFS)

---

## Conclusion

This architecture provides a robust, scalable, and maintainable system for automated document processing. The modular design allows for easy updates and extensions, while the multi-engine approach ensures high accuracy across various document types and conditions.
