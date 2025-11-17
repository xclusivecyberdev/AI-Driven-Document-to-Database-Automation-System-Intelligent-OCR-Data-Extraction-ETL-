# API Documentation

## Base URL

```
http://localhost:8000/api/v1
```

## Authentication

Most endpoints require authentication using Bearer tokens.

```http
Authorization: Bearer <your_access_token>
```

## Endpoints

### Health Check

#### GET `/health`

Check if the API is running.

**Response:**
```json
{
  "status": "healthy",
  "version": "1.0.0"
}
```

---

### Document Management

#### POST `/documents/upload`

Upload a single document for processing.

**Parameters:**
- `file` (form-data, required): Document file
- `document_type` (query, optional): Type of document (default: "invoice")
  - Options: `invoice`, `receipt`, `purchase_order`, `contract`, `form`, `other`
- `process_immediately` (query, optional): Process immediately or queue (default: true)

**Request:**
```bash
curl -X POST "http://localhost:8000/api/v1/documents/upload?document_type=invoice" \
  -H "Content-Type: multipart/form-data" \
  -F "file=@invoice.pdf"
```

**Response:**
```json
{
  "message": "Document uploaded and processed successfully",
  "document_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "completed",
  "extracted_data": {
    "invoice_number": "INV-2024-001",
    "date": "2024-01-15T00:00:00",
    "vendor_name": "Acme Corporation",
    "total_amount": 1250.50,
    "line_items": [...]
  },
  "requires_review": false
}
```

---

#### POST `/documents/batch`

Upload multiple documents for batch processing.

**Parameters:**
- `files` (form-data, required): Multiple document files
- `document_type` (query, optional): Type of documents

**Request:**
```bash
curl -X POST "http://localhost:8000/api/v1/documents/batch?document_type=invoice" \
  -F "files=@invoice1.pdf" \
  -F "files=@invoice2.pdf" \
  -F "files=@invoice3.pdf"
```

**Response:**
```json
{
  "message": "Batch processed successfully",
  "batch_id": "batch-550e8400-e29b",
  "total_documents": 3,
  "successful": 3,
  "failed": 0
}
```

---

#### GET `/documents/{document_id}`

Get details of a specific document.

**Parameters:**
- `document_id` (path, required): Document ID

**Response:**
```json
{
  "document_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "completed",
  "document_type": "invoice",
  "extracted_data": {...},
  "validation": {
    "is_valid": true,
    "errors": [],
    "warnings": []
  },
  "ocr_confidence": 0.95,
  "processing_time": 3.45,
  "started_at": "2024-01-15T10:30:00Z",
  "completed_at": "2024-01-15T10:30:03Z"
}
```

---

#### GET `/documents`

List all documents with pagination and filters.

**Parameters:**
- `skip` (query, optional): Number of documents to skip (default: 0)
- `limit` (query, optional): Maximum number of documents (default: 50)
- `document_type` (query, optional): Filter by document type
- `status` (query, optional): Filter by status

**Request:**
```bash
curl "http://localhost:8000/api/v1/documents?limit=10&document_type=invoice&status=completed"
```

**Response:**
```json
{
  "documents": [...],
  "total": 150,
  "skip": 0,
  "limit": 10
}
```

---

#### PUT `/documents/{document_id}`

Update document data (e.g., after manual review).

**Parameters:**
- `document_id` (path, required): Document ID

**Request Body:**
```json
{
  "extracted_data": {
    "invoice_number": "INV-2024-001-CORRECTED",
    "total_amount": 1300.00
  }
}
```

**Response:**
```json
{
  "document_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "completed",
  "extracted_data": {...}
}
```

---

#### DELETE `/documents/{document_id}`

Delete a document.

**Parameters:**
- `document_id` (path, required): Document ID

**Response:**
```json
{
  "message": "Document deleted successfully"
}
```

---

### Document Actions

#### POST `/documents/{document_id}/approve`

Approve a document after review.

**Parameters:**
- `document_id` (path, required): Document ID

**Response:**
```json
{
  "message": "Document approved successfully"
}
```

---

#### POST `/documents/{document_id}/reject`

Reject a document.

**Parameters:**
- `document_id` (path, required): Document ID
- `reason` (query, optional): Rejection reason

**Response:**
```json
{
  "message": "Document rejected successfully"
}
```

---

### Analytics

#### GET `/analytics/summary`

Get analytics summary.

**Response:**
```json
{
  "total_documents": 1500,
  "by_status": {
    "completed": 1200,
    "processing": 50,
    "failed": 10,
    "review_required": 240
  },
  "by_type": {
    "invoice": 800,
    "receipt": 400,
    "purchase_order": 200,
    "contract": 100
  },
  "avg_processing_time": 3.2
}
```

---

## Data Models

### Document

```typescript
interface Document {
  document_id: string;
  file_path: string;
  document_type: DocumentType;
  status: ProcessingStatus;
  extracted_data: ExtractedData;
  validation: ValidationResult;
  ocr_confidence: number;
  requires_review: boolean;
  processing_time: number;
  started_at: string;
  completed_at: string;
}

type DocumentType =
  | "invoice"
  | "receipt"
  | "purchase_order"
  | "contract"
  | "form"
  | "other";

type ProcessingStatus =
  | "uploaded"
  | "processing"
  | "completed"
  | "failed"
  | "review_required"
  | "approved"
  | "rejected";
```

### Extracted Data

```typescript
interface ExtractedData {
  // Invoice fields
  invoice_number?: string;
  po_number?: string;
  date?: string;
  due_date?: string;

  // Financial
  subtotal?: number;
  tax_amount?: number;
  total_amount?: number;
  currency?: string;

  // Parties
  vendor_name?: string;
  vendor_address?: string;
  vendor_tax_id?: string;
  customer_name?: string;
  customer_address?: string;

  // Contact
  email?: string;
  phone?: string;

  // Line items
  line_items?: LineItem[];

  // Entities
  entities?: Entity[];

  // Metadata
  document_type: string;
  extraction_confidence: number;
}
```

### Line Item

```typescript
interface LineItem {
  description: string;
  quantity?: number;
  unit_price?: number;
  total?: number;
}
```

### Validation Result

```typescript
interface ValidationResult {
  is_valid: boolean;
  errors: ValidationError[];
  warnings: ValidationWarning[];
  suggestions: Suggestion[];
}

interface ValidationError {
  field: string;
  message: string;
  type: "error";
}

interface ValidationWarning {
  field: string;
  message: string;
  type: "warning";
}

interface Suggestion {
  field: string;
  suggested_value: any;
  reason: string;
}
```

## Error Responses

All error responses follow this format:

```json
{
  "detail": "Error message describing what went wrong"
}
```

### HTTP Status Codes

- `200 OK`: Request successful
- `202 Accepted`: Request accepted for processing
- `400 Bad Request`: Invalid request parameters
- `404 Not Found`: Resource not found
- `500 Internal Server Error`: Server error

## Rate Limiting

API endpoints are rate-limited to:
- 100 requests per minute per IP address
- 1000 requests per hour per authenticated user

## Webhooks

Configure webhooks to receive real-time notifications:

```json
{
  "event": "document.completed",
  "document_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "completed",
  "timestamp": "2024-01-15T10:30:03Z"
}
```

Supported events:
- `document.uploaded`
- `document.processing`
- `document.completed`
- `document.failed`
- `document.review_required`
- `document.approved`
- `document.rejected`

## SDK Examples

### Python

```python
import requests

API_URL = "http://localhost:8000/api/v1"

# Upload document
with open("invoice.pdf", "rb") as f:
    response = requests.post(
        f"{API_URL}/documents/upload",
        files={"file": f},
        params={"document_type": "invoice"}
    )
    result = response.json()
    print(f"Document ID: {result['document_id']}")

# Get document details
response = requests.get(f"{API_URL}/documents/{result['document_id']}")
document = response.json()
print(f"Total Amount: ${document['extracted_data']['total_amount']}")
```

### JavaScript/TypeScript

```typescript
// Upload document
const formData = new FormData();
formData.append('file', fileInput.files[0]);

const response = await fetch(
  'http://localhost:8000/api/v1/documents/upload?document_type=invoice',
  {
    method: 'POST',
    body: formData,
  }
);

const result = await response.json();
console.log('Document ID:', result.document_id);

// Get document details
const docResponse = await fetch(
  `http://localhost:8000/api/v1/documents/${result.document_id}`
);
const document = await docResponse.json();
console.log('Total:', document.extracted_data.total_amount);
```

### cURL

```bash
# Upload
curl -X POST "http://localhost:8000/api/v1/documents/upload" \
  -F "file=@invoice.pdf" \
  -F "document_type=invoice"

# Get document
curl "http://localhost:8000/api/v1/documents/{document_id}"

# Approve document
curl -X POST "http://localhost:8000/api/v1/documents/{document_id}/approve"
```
