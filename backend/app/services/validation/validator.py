"""Data validation with business rules."""

import re
from typing import Dict, List, Optional, Any
from datetime import datetime
import dateparser
from decimal import Decimal, InvalidOperation
import logging

logger = logging.getLogger(__name__)


class ValidationResult:
    """Validation result container."""

    def __init__(self):
        self.is_valid = True
        self.errors = []
        self.warnings = []
        self.suggestions = []

    def add_error(self, field: str, message: str):
        """Add validation error."""
        self.is_valid = False
        self.errors.append({"field": field, "message": message, "type": "error"})

    def add_warning(self, field: str, message: str):
        """Add validation warning."""
        self.warnings.append({"field": field, "message": message, "type": "warning"})

    def add_suggestion(self, field: str, suggested_value: Any, reason: str):
        """Add suggestion for field correction."""
        self.suggestions.append(
            {"field": field, "suggested_value": suggested_value, "reason": reason}
        )

    def to_dict(self) -> Dict:
        """Convert to dictionary."""
        return {
            "is_valid": self.is_valid,
            "errors": self.errors,
            "warnings": self.warnings,
            "suggestions": self.suggestions,
        }


class DocumentValidator:
    """Validate extracted document data against business rules."""

    def __init__(self, rules_config: Optional[Dict] = None):
        """Initialize validator.

        Args:
            rules_config: Configuration for validation rules
        """
        self.rules_config = rules_config or self._default_rules()

    def _default_rules(self) -> Dict:
        """Get default validation rules."""
        return {
            "required_fields": {
                "invoice": [
                    "invoice_number",
                    "date",
                    "vendor_name",
                    "total_amount",
                ],
                "receipt": ["date", "total_amount", "vendor_name"],
                "purchase_order": ["po_number", "date", "vendor_name", "total_amount"],
            },
            "date_format": "%Y-%m-%d",
            "currency_formats": ["USD", "EUR", "GBP"],
            "min_amount": 0.01,
            "max_amount": 1000000.00,
            "invoice_number_pattern": r"^[A-Z0-9-]{3,20}$",
            "tax_rate_range": {"min": 0.0, "max": 0.30},
        }

    def validate(self, data: Dict, document_type: str = "invoice") -> ValidationResult:
        """Validate document data.

        Args:
            data: Extracted document data
            document_type: Type of document

        Returns:
            ValidationResult
        """
        result = ValidationResult()

        # Check required fields
        self._validate_required_fields(data, document_type, result)

        # Validate specific fields
        if "invoice_number" in data:
            self._validate_invoice_number(data["invoice_number"], result)

        if "date" in data:
            self._validate_date(data["date"], result)

        if "due_date" in data and "date" in data:
            self._validate_due_date(data["date"], data["due_date"], result)

        if "total_amount" in data:
            self._validate_amount(data["total_amount"], "total_amount", result)

        if "tax_amount" in data:
            self._validate_amount(data["tax_amount"], "tax_amount", result)

        if "subtotal" in data and "tax_amount" in data and "total_amount" in data:
            self._validate_amount_consistency(
                data["subtotal"], data["tax_amount"], data["total_amount"], result
            )

        if "email" in data:
            self._validate_email(data["email"], result)

        if "phone" in data:
            self._validate_phone(data["phone"], result)

        if "vendor_name" in data:
            self._validate_vendor(data["vendor_name"], result)

        if "line_items" in data:
            self._validate_line_items(data["line_items"], result)

        logger.info(
            f"Validation complete: {len(result.errors)} errors, "
            f"{len(result.warnings)} warnings"
        )

        return result

    def _validate_required_fields(
        self, data: Dict, document_type: str, result: ValidationResult
    ):
        """Validate required fields are present."""
        required = self.rules_config["required_fields"].get(document_type, [])

        for field in required:
            if field not in data or not data[field]:
                result.add_error(field, f"Required field '{field}' is missing")

    def _validate_invoice_number(self, invoice_number: str, result: ValidationResult):
        """Validate invoice number format."""
        pattern = self.rules_config.get("invoice_number_pattern")

        if not pattern:
            return

        if not re.match(pattern, str(invoice_number)):
            result.add_warning(
                "invoice_number",
                f"Invoice number '{invoice_number}' doesn't match expected pattern",
            )

    def _validate_date(self, date_value: Any, result: ValidationResult, field: str = "date"):
        """Validate date format and reasonableness."""
        try:
            # Try to parse date if string
            if isinstance(date_value, str):
                parsed_date = dateparser.parse(date_value)
                if not parsed_date:
                    result.add_error(field, f"Invalid date format: {date_value}")
                    return
            elif isinstance(date_value, datetime):
                parsed_date = date_value
            else:
                result.add_error(field, f"Invalid date type: {type(date_value)}")
                return

            # Check if date is reasonable (not in far future or past)
            now = datetime.now()
            years_diff = abs((now - parsed_date).days / 365.25)

            if years_diff > 10:
                result.add_warning(
                    field,
                    f"Date is {years_diff:.1f} years from present, please verify",
                )

        except Exception as e:
            result.add_error(field, f"Date validation failed: {str(e)}")

    def _validate_due_date(
        self, invoice_date: Any, due_date: Any, result: ValidationResult
    ):
        """Validate due date is after invoice date."""
        try:
            inv_date = (
                dateparser.parse(invoice_date)
                if isinstance(invoice_date, str)
                else invoice_date
            )
            dd = dateparser.parse(due_date) if isinstance(due_date, str) else due_date

            if inv_date and dd and dd < inv_date:
                result.add_error(
                    "due_date", "Due date cannot be before invoice date"
                )

        except Exception as e:
            result.add_warning("due_date", f"Could not validate due date: {str(e)}")

    def _validate_amount(
        self, amount: Any, field: str, result: ValidationResult
    ):
        """Validate monetary amount."""
        try:
            # Convert to Decimal for precise validation
            if isinstance(amount, str):
                amount = amount.replace("$", "").replace(",", "").strip()

            decimal_amount = Decimal(str(amount))

            # Check range
            min_amount = Decimal(str(self.rules_config.get("min_amount", 0.01)))
            max_amount = Decimal(str(self.rules_config.get("max_amount", 1000000)))

            if decimal_amount < min_amount:
                result.add_warning(
                    field, f"Amount {decimal_amount} is below minimum {min_amount}"
                )

            if decimal_amount > max_amount:
                result.add_warning(
                    field, f"Amount {decimal_amount} exceeds maximum {max_amount}"
                )

            # Check reasonable decimal places (max 2 for currency)
            if decimal_amount.as_tuple().exponent < -2:
                result.add_warning(
                    field, f"Amount has more than 2 decimal places: {decimal_amount}"
                )

        except (ValueError, InvalidOperation) as e:
            result.add_error(field, f"Invalid amount format: {amount}")

    def _validate_amount_consistency(
        self, subtotal: Any, tax: Any, total: Any, result: ValidationResult
    ):
        """Validate that subtotal + tax = total."""
        try:
            sub = Decimal(str(subtotal))
            tax_amt = Decimal(str(tax))
            total_amt = Decimal(str(total))

            calculated_total = sub + tax_amt

            # Allow small rounding differences
            diff = abs(calculated_total - total_amt)
            if diff > Decimal("0.02"):
                result.add_error(
                    "total_amount",
                    f"Total amount mismatch: {subtotal} + {tax} = {calculated_total}, "
                    f"but total is {total}",
                )
                result.add_suggestion(
                    "total_amount",
                    float(calculated_total),
                    "Calculated from subtotal + tax",
                )

        except Exception as e:
            result.add_warning(
                "total_amount", f"Could not validate amount consistency: {str(e)}"
            )

    def _validate_email(self, email: str, result: ValidationResult):
        """Validate email format."""
        pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"

        if not re.match(pattern, email):
            result.add_error("email", f"Invalid email format: {email}")

    def _validate_phone(self, phone: str, result: ValidationResult):
        """Validate phone number format."""
        # Remove common separators
        cleaned = re.sub(r"[-.\s()]", "", phone)

        # Check if it's numeric and reasonable length
        if not cleaned.isdigit() or len(cleaned) < 10 or len(cleaned) > 15:
            result.add_warning("phone", f"Phone number format may be invalid: {phone}")

    def _validate_vendor(self, vendor_name: str, result: ValidationResult):
        """Validate vendor name."""
        # Basic checks
        if len(vendor_name) < 2:
            result.add_warning(
                "vendor_name", f"Vendor name seems too short: {vendor_name}"
            )

        # Check for common OCR errors (all uppercase, weird characters)
        if vendor_name.isupper() and len(vendor_name) > 20:
            result.add_warning(
                "vendor_name",
                "Vendor name is all uppercase - possible OCR error",
            )

    def _validate_line_items(self, line_items: List[Dict], result: ValidationResult):
        """Validate line items."""
        if not line_items:
            result.add_warning("line_items", "No line items found")
            return

        for i, item in enumerate(line_items):
            # Check required fields
            if "description" not in item or not item["description"]:
                result.add_warning(
                    f"line_items[{i}]", "Line item missing description"
                )

            if "quantity" in item:
                try:
                    qty = int(item["quantity"])
                    if qty <= 0:
                        result.add_error(
                            f"line_items[{i}]", f"Invalid quantity: {qty}"
                        )
                except (ValueError, TypeError):
                    result.add_error(
                        f"line_items[{i}]",
                        f"Invalid quantity format: {item['quantity']}",
                    )

            if "unit_price" in item:
                try:
                    price = Decimal(str(item["unit_price"]))
                    if price < 0:
                        result.add_error(
                            f"line_items[{i}]", f"Negative unit price: {price}"
                        )
                except (ValueError, InvalidOperation):
                    result.add_error(
                        f"line_items[{i}]",
                        f"Invalid unit price: {item['unit_price']}",
                    )

            # Validate total = quantity * unit_price
            if all(k in item for k in ["quantity", "unit_price", "total"]):
                try:
                    qty = Decimal(str(item["quantity"]))
                    price = Decimal(str(item["unit_price"]))
                    total = Decimal(str(item["total"]))

                    calculated = qty * price
                    diff = abs(calculated - total)

                    if diff > Decimal("0.02"):
                        result.add_warning(
                            f"line_items[{i}]",
                            f"Line item total mismatch: {qty} * {price} = {calculated}, "
                            f"but total is {total}",
                        )
                except Exception:
                    pass


class DuplicateDetector:
    """Detect duplicate documents."""

    def __init__(self, db_connection=None):
        """Initialize duplicate detector.

        Args:
            db_connection: Database connection
        """
        self.db = db_connection

    def check_duplicate(
        self, data: Dict, document_type: str = "invoice"
    ) -> Dict:
        """Check if document is duplicate.

        Args:
            data: Document data
            document_type: Type of document

        Returns:
            Dictionary with duplicate check results
        """
        # This would query the database for similar documents
        # For now, return a simple structure

        result = {
            "is_duplicate": False,
            "confidence": 0.0,
            "similar_documents": [],
            "match_fields": [],
        }

        # In production, implement database queries to check:
        # - Same invoice number
        # - Same vendor + amount + date
        # - Similar content (fuzzy matching)

        return result


class AnomalyDetector:
    """Detect anomalies in extracted data."""

    def detect_anomalies(
        self, data: Dict, historical_data: Optional[List[Dict]] = None
    ) -> List[Dict]:
        """Detect anomalies in document data.

        Args:
            data: Current document data
            historical_data: Historical documents for comparison

        Returns:
            List of detected anomalies
        """
        anomalies = []

        # Check for unusually high amounts
        if "total_amount" in data:
            amount = float(data["total_amount"])

            # Simple rule-based anomaly detection
            if amount > 50000:
                anomalies.append(
                    {
                        "field": "total_amount",
                        "type": "unusual_amount",
                        "severity": "high",
                        "message": f"Unusually high amount: ${amount:,.2f}",
                    }
                )

        # Check for weekend dates
        if "date" in data:
            try:
                date = (
                    dateparser.parse(data["date"])
                    if isinstance(data["date"], str)
                    else data["date"]
                )
                if date and date.weekday() >= 5:  # Saturday or Sunday
                    anomalies.append(
                        {
                            "field": "date",
                            "type": "weekend_date",
                            "severity": "low",
                            "message": f"Document dated on weekend: {date.strftime('%Y-%m-%d')}",
                        }
                    )
            except Exception:
                pass

        # Check for unusual tax rates
        if "tax_amount" in data and "subtotal" in data:
            try:
                tax = float(data["tax_amount"])
                subtotal = float(data["subtotal"])
                if subtotal > 0:
                    tax_rate = tax / subtotal

                    if tax_rate < 0 or tax_rate > 0.30:
                        anomalies.append(
                            {
                                "field": "tax_amount",
                                "type": "unusual_tax_rate",
                                "severity": "medium",
                                "message": f"Unusual tax rate: {tax_rate:.2%}",
                            }
                        )
            except Exception:
                pass

        return anomalies
