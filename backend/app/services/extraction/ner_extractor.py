"""Named Entity Recognition for document extraction."""

import spacy
from transformers import pipeline, AutoTokenizer, AutoModelForTokenClassification
import re
from typing import List, Dict, Optional
import logging
from datetime import datetime
import dateparser

logger = logging.getLogger(__name__)


class NERExtractor:
    """Named Entity Recognition using spaCy and transformers."""

    def __init__(
        self,
        spacy_model: str = "en_core_web_sm",
        transformer_model: Optional[str] = None,
    ):
        """Initialize NER extractor.

        Args:
            spacy_model: spaCy model name
            transformer_model: Transformer model name (optional)
        """
        # Load spaCy model
        try:
            self.nlp = spacy.load(spacy_model)
            logger.info(f"Loaded spaCy model: {spacy_model}")
        except Exception as e:
            logger.error(f"Failed to load spaCy model: {e}")
            self.nlp = None

        # Load transformer model (optional)
        self.transformer_ner = None
        if transformer_model:
            try:
                self.transformer_ner = pipeline(
                    "ner",
                    model=transformer_model,
                    aggregation_strategy="simple",
                )
                logger.info(f"Loaded transformer model: {transformer_model}")
            except Exception as e:
                logger.error(f"Failed to load transformer model: {e}")

    def extract_entities_spacy(self, text: str) -> List[Dict]:
        """Extract entities using spaCy.

        Args:
            text: Input text

        Returns:
            List of extracted entities
        """
        if not self.nlp:
            return []

        doc = self.nlp(text)

        entities = []
        for ent in doc.ents:
            entities.append(
                {
                    "text": ent.text,
                    "label": ent.label_,
                    "start": ent.start_char,
                    "end": ent.end_char,
                    "confidence": 0.9,  # spaCy doesn't provide confidence
                    "method": "spacy",
                }
            )

        return entities

    def extract_entities_transformer(self, text: str) -> List[Dict]:
        """Extract entities using transformer model.

        Args:
            text: Input text

        Returns:
            List of extracted entities
        """
        if not self.transformer_ner:
            return []

        # Split text into chunks if too long (transformer limit)
        max_length = 512
        chunks = [text[i : i + max_length] for i in range(0, len(text), max_length)]

        all_entities = []
        offset = 0

        for chunk in chunks:
            try:
                results = self.transformer_ner(chunk)

                for entity in results:
                    all_entities.append(
                        {
                            "text": entity["word"],
                            "label": entity["entity_group"],
                            "start": entity["start"] + offset,
                            "end": entity["end"] + offset,
                            "confidence": entity["score"],
                            "method": "transformer",
                        }
                    )

                offset += len(chunk)

            except Exception as e:
                logger.error(f"Transformer NER failed on chunk: {e}")
                continue

        return all_entities

    def extract_entities(
        self, text: str, method: str = "both"
    ) -> List[Dict]:
        """Extract entities using specified method.

        Args:
            text: Input text
            method: Extraction method ('spacy', 'transformer', 'both')

        Returns:
            List of extracted entities
        """
        entities = []

        if method in ["spacy", "both"]:
            spacy_entities = self.extract_entities_spacy(text)
            entities.extend(spacy_entities)

        if method in ["transformer", "both"]:
            transformer_entities = self.extract_entities_transformer(text)
            entities.extend(transformer_entities)

        # Deduplicate and merge entities
        if method == "both":
            entities = self._merge_entities(entities)

        return entities

    def _merge_entities(self, entities: List[Dict]) -> List[Dict]:
        """Merge overlapping entities from different methods.

        Args:
            entities: List of entities

        Returns:
            Merged entities
        """
        if not entities:
            return []

        # Sort by start position
        sorted_entities = sorted(entities, key=lambda x: x["start"])

        merged = []
        current = sorted_entities[0]

        for entity in sorted_entities[1:]:
            # Check for overlap
            if entity["start"] <= current["end"]:
                # Choose entity with higher confidence
                if entity["confidence"] > current["confidence"]:
                    current = entity
            else:
                merged.append(current)
                current = entity

        merged.append(current)
        return merged

    def extract_invoice_fields(self, text: str) -> Dict:
        """Extract invoice-specific fields.

        Args:
            text: Invoice text

        Returns:
            Dictionary of extracted fields
        """
        fields = {}

        # Extract entities
        entities = self.extract_entities(text)

        # Process entities for invoice fields
        for entity in entities:
            label = entity["label"]
            text_value = entity["text"]

            if label in ["ORG", "ORGANIZATION"]:
                if "vendor_name" not in fields:
                    fields["vendor_name"] = text_value

            elif label in ["PERSON"]:
                if "contact_person" not in fields:
                    fields["contact_person"] = text_value

            elif label in ["MONEY", "CARDINAL"]:
                # Try to extract monetary values
                money_match = re.search(r"\$?[\d,]+\.?\d*", text_value)
                if money_match:
                    amount = money_match.group().replace("$", "").replace(",", "")
                    try:
                        if "total_amount" not in fields:
                            fields["total_amount"] = float(amount)
                    except ValueError:
                        pass

            elif label in ["DATE"]:
                # Parse date
                parsed_date = dateparser.parse(text_value)
                if parsed_date:
                    if "date" not in fields:
                        fields["date"] = parsed_date.isoformat()

            elif label in ["GPE", "LOC", "LOCATION"]:
                if "location" not in fields:
                    fields["location"] = text_value

        # Additional pattern-based extraction
        invoice_patterns = self._extract_with_patterns(text)
        fields.update(invoice_patterns)

        return fields

    def _extract_with_patterns(self, text: str) -> Dict:
        """Extract fields using regex patterns.

        Args:
            text: Input text

        Returns:
            Dictionary of extracted fields
        """
        fields = {}

        # Invoice number patterns
        invoice_patterns = [
            r"(?:invoice|inv)[\s#:]*([A-Z0-9-]+)",
            r"invoice\s+(?:number|no|#)[\s:]*([A-Z0-9-]+)",
            r"INV[-\s]?(\d+)",
        ]

        for pattern in invoice_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                fields["invoice_number"] = match.group(1)
                break

        # PO number patterns
        po_patterns = [
            r"P\.?O\.?\s+(?:number|no|#)?[\s:]*([A-Z0-9-]+)",
            r"purchase\s+order[\s#:]*([A-Z0-9-]+)",
        ]

        for pattern in po_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                fields["po_number"] = match.group(1)
                break

        # Total amount patterns
        total_patterns = [
            r"total[\s:]*\$?[\s]*([\d,]+\.?\d*)",
            r"amount\s+due[\s:]*\$?[\s]*([\d,]+\.?\d*)",
            r"balance\s+due[\s:]*\$?[\s]*([\d,]+\.?\d*)",
        ]

        for pattern in total_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                try:
                    amount = match.group(1).replace(",", "")
                    fields["total_amount"] = float(amount)
                    break
                except ValueError:
                    pass

        # Tax patterns
        tax_patterns = [
            r"tax[\s:]*\$?[\s]*([\d,]+\.?\d*)",
            r"vat[\s:]*\$?[\s]*([\d,]+\.?\d*)",
            r"GST[\s:]*\$?[\s]*([\d,]+\.?\d*)",
        ]

        for pattern in tax_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                try:
                    amount = match.group(1).replace(",", "")
                    fields["tax_amount"] = float(amount)
                    break
                except ValueError:
                    pass

        # Date patterns
        date_patterns = [
            r"date[\s:]*(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})",
            r"(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})",
            r"(\w+\s+\d{1,2},?\s+\d{4})",
        ]

        for pattern in date_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match and "date" not in fields:
                parsed_date = dateparser.parse(match.group(1))
                if parsed_date:
                    fields["date"] = parsed_date.isoformat()
                    break

        # Email patterns
        email_pattern = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"
        email_match = re.search(email_pattern, text)
        if email_match:
            fields["email"] = email_match.group()

        # Phone patterns
        phone_pattern = r"\b(?:\+?1[-.\s]?)?\(?([0-9]{3})\)?[-.\s]?([0-9]{3})[-.\s]?([0-9]{4})\b"
        phone_match = re.search(phone_pattern, text)
        if phone_match:
            fields["phone"] = phone_match.group()

        return fields

    def extract_line_items(self, text: str, table_data: Optional[List[Dict]] = None) -> List[Dict]:
        """Extract line items from invoice.

        Args:
            text: Invoice text
            table_data: Optional table data from table extractor

        Returns:
            List of line items
        """
        line_items = []

        # If we have table data, process it
        if table_data:
            for table in table_data:
                items = self._parse_line_items_from_table(table)
                line_items.extend(items)

        # If no table data or need more items, try text extraction
        if not line_items:
            line_items = self._extract_line_items_from_text(text)

        return line_items

    def _parse_line_items_from_table(self, table: Dict) -> List[Dict]:
        """Parse line items from table data.

        Args:
            table: Table dictionary

        Returns:
            List of line items
        """
        items = []
        data = table.get("data", [])

        for row in data:
            # Try to identify columns (description, quantity, unit_price, total)
            item = {}

            # This is a simple heuristic - in production, you'd want more sophisticated logic
            for key, value in row.items():
                if isinstance(value, str):
                    # Check if it's a monetary value
                    money_match = re.search(r"\$?([\d,]+\.?\d*)", value)
                    if money_match:
                        amount = float(money_match.group(1).replace(",", ""))
                        if "unit_price" not in item:
                            item["unit_price"] = amount
                        elif "total" not in item:
                            item["total"] = amount

                    # Check if it's a quantity
                    qty_match = re.match(r"^\d+$", value.strip())
                    if qty_match and "quantity" not in item:
                        item["quantity"] = int(value)

                    # Otherwise, treat as description
                    if "description" not in item and len(value) > 5:
                        item["description"] = value

            if item:
                items.append(item)

        return items

    def _extract_line_items_from_text(self, text: str) -> List[Dict]:
        """Extract line items from raw text.

        Args:
            text: Invoice text

        Returns:
            List of line items
        """
        # This is a simplified implementation
        # In production, you'd use more sophisticated NLP
        items = []

        # Split into lines
        lines = text.split("\n")

        for line in lines:
            # Look for lines with both quantity and price patterns
            qty_pattern = r"\b(\d+)\b"
            price_pattern = r"\$?([\d,]+\.?\d{2})"

            qty_match = re.search(qty_pattern, line)
            price_matches = re.findall(price_pattern, line)

            if qty_match and len(price_matches) >= 1:
                # Extract description (text before numbers)
                desc_match = re.match(r"^([A-Za-z\s]+)", line)

                item = {
                    "description": desc_match.group(1).strip() if desc_match else "",
                    "quantity": int(qty_match.group(1)),
                }

                if len(price_matches) >= 1:
                    item["unit_price"] = float(price_matches[0].replace(",", ""))

                if len(price_matches) >= 2:
                    item["total"] = float(price_matches[-1].replace(",", ""))

                items.append(item)

        return items
