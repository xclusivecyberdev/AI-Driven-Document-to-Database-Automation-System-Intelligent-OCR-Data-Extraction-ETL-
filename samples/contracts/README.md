# Sample Invoices

Place sample invoice documents here for testing the system.

## Supported Formats

- PDF (.pdf)
- PNG (.png)
- JPEG (.jpg, .jpeg)
- TIFF (.tiff)
- BMP (.bmp)

## Sample Data Structure

Invoices should contain:
- Invoice number (e.g., INV-2024-001)
- Date
- Vendor name and address
- Customer name and address
- Line items (description, quantity, unit price, total)
- Subtotal
- Tax amount
- Total amount
- Payment terms

## Testing

```bash
# Upload a sample invoice via API
curl -X POST "http://localhost:8000/api/v1/documents/upload?document_type=invoice" \
  -F "file=@sample_invoice.pdf"

# Or use the web dashboard at http://localhost:3000/upload
```
