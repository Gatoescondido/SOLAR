import re
import json

class LogProcessor:
    def __init__(self, filters=None):
        """
        filters: list of strings or regex patterns to look for.
        """
        self.filters = filters if filters else ["OCPP", "Error", "Exception"]
        self.transactions = {} # transactionId -> {start_time, stop_time, meter_values_count, max_power, total_energy}
        self.current_transaction = None
        
        # Statistics
        self.stats = {
            "error_count": 0,
            "exception_count": 0,
            "ocpp_count": 0,
            "vdv_count": 0,
            "total_lines": 0
        }

    def process_line(self, line):
        """
        Returns a tuple (is_relevant, formatted_line, category, extra_data)
        """
        line = line.strip()
        if not line:
            return False, line, None, None

        category = None
        is_relevant = False
        extra_data = {}

        # Check for matches
        self.stats["total_lines"] += 1
        
        for filter_key in self.filters:
            if re.search(filter_key, line, re.IGNORECASE):
                is_relevant = True
                category = filter_key
                
                # Update stats based on category
                if "error" in category.lower():
                    self.stats["error_count"] += 1
                elif "exception" in category.lower():
                    self.stats["exception_count"] += 1
                elif "ocpp" in category.lower():
                    self.stats["ocpp_count"] += 1
                elif "vdv" in category.lower():
                    self.stats["vdv_count"] += 1
                
                break
        
        if "OCPP" in line:
            self._parse_ocpp(line, extra_data)

        return is_relevant, line, category, extra_data

    def _parse_ocpp(self, line, extra_data):
        # Extract Action
        # Assuming format: ... [OCPP] Sending/Received ActionName {json}
        action_match = re.search(r'\[OCPP\] (?:Sending|Received) (\w+)', line)
        if action_match:
            extra_data["action"] = action_match.group(1)

        # Simple regex to extract JSON-like content from log line
        json_match = re.search(r'(\{.*\})', line)
        if json_match:
            try:
                data = json.loads(json_match.group(1))
                
                # Common fields
                if "idTag" in data:
                    extra_data["idTag"] = data["idTag"]
                if "status" in data: # Status in StatusNotification or idTagInfo
                    extra_data["status"] = data["status"]
                if "errorCode" in data:
                    extra_data["errorCode"] = data["errorCode"]
                
                # Nested status in idTagInfo (AuthorizeResponse, StartTransactionResponse)
                if "idTagInfo" in data and "status" in data["idTagInfo"]:
                    extra_data["status"] = data["idTagInfo"]["status"]

                # DataTransfer - Cost information
                if "vendorId" in data and data.get("vendorId") == "AdhocPayment":
                    if "messageId" in data and data.get("messageId") == "RunningCost":
                        extra_data["vendorId"] = data["vendorId"]
                        extra_data["messageId"] = data["messageId"]
                        
                        # Parse the data field which contains JSON string
                        if "data" in data:
                            try:
                                cost_data = json.loads(data["data"])
                                if "txId" in cost_data:
                                    extra_data["cost_txId"] = cost_data["txId"]
                                    tx_id = cost_data["txId"]
                                    # Update transaction running cost if it exists
                                    if tx_id in self.transactions:
                                        if "cost" in cost_data:
                                            self.transactions[tx_id]["running_cost"] = cost_data["cost"]
                                            extra_data["running_cost"] = cost_data["cost"]
                                if "cost" in cost_data:
                                    extra_data["running_cost"] = cost_data["cost"]
                                if "description" in cost_data:
                                    # Extract description in Portuguese (or English as fallback)
                                    desc = cost_data["description"]
                                    if "pt" in desc:
                                        extra_data["cost_description"] = desc["pt"]
                                    elif "en" in desc:
                                        extra_data["cost_description"] = desc["en"]
                            except:
                                pass  # JSON parse error on data field
                    
                    # DataTransfer - FinalCost (Receipt)
                    elif "messageId" in data and data.get("messageId") == "FinalCost":
                        extra_data["vendorId"] = data.get("vendorId", "")
                        extra_data["messageId"] = data["messageId"]
                        
                        # Parse the data field which contains JSON string
                        if "data" in data:
                            try:
                                cost_data = json.loads(data["data"])
                                if "txId" in cost_data:
                                    extra_data["cost_txId"] = cost_data["txId"]
                                if "cost" in cost_data:
                                    extra_data["final_cost"] = cost_data["cost"]
                                if "description" in cost_data:
                                    desc = cost_data["description"]
                                    if "pt" in desc:
                                        extra_data["cost_description"] = desc["pt"]
                                    elif "en" in desc:
                                        extra_data["cost_description"] = desc["en"]
                                
                                # Extract receipt information
                                if "receiptInformation" in cost_data:
                                    receipt = cost_data["receiptInformation"]
                                    if "receiptNumber" in receipt:
                                        extra_data["receipt_number"] = receipt["receiptNumber"]
                                    if "totalPriceIncVAT" in receipt:
                                        extra_data["total_price"] = receipt["totalPriceIncVAT"]
                                    if "totalVATAmount" in receipt:
                                        extra_data["total_vat"] = receipt["totalVATAmount"]
                                    if "currencyISOCode" in receipt:
                                        extra_data["currency"] = receipt["currencyISOCode"]
                                    
                                    # Extract energy quantity from products
                                    if "products" in receipt:
                                        for product in receipt["products"]:
                                            if "Energie" in product.get("name", ""):
                                                if "quantity" in product:
                                                    extra_data["energy_quantity"] = product["quantity"]
                                                if "quantityCode" in product:
                                                    extra_data["energy_unit"] = product["quantityCode"]
                                                if "unitPriceIncVAT" in product:
                                                    extra_data["energy_price_per_unit"] = product["unitPriceIncVAT"]
                            except:
                                pass  # JSON parse error on data field

                # StartTransaction
                if "transactionId" in data:
                    tid = data["transactionId"]
                    extra_data["transactionId"] = tid
                    
                    if tid not in self.transactions:
                        self.transactions[tid] = {
                            "meter_values": 0, 
                            "energy_wh": 0, 
                            "max_power_w": 0, 
                            "start_time": None, 
                            "last_update": None,
                            "first_energy": None,
                            "last_energy": None,
                            "first_soc": None,
                            "last_soc": None,
                            "first_soc": None,
                            "last_soc": None,
                            "current_power": 0,
                            "status": "Active",
                            "running_cost": 0,
                            "final_cost": None
                        }
                    
                    self.transactions[tid]["last_update"] = line.split(" ")[0] # Rough timestamp extraction

                    # MeterValues
                    if "meterValue" in data:
                        self.transactions[tid]["meter_values"] += len(data["meterValue"])
                        for mv in data["meterValue"]:
                            for sv in mv.get("sampledValue", []):
                                val = float(sv.get("value", 0))
                                unit = sv.get("unit", "")
                                measurand = sv.get("measurand", "")
                                
                                if unit == "W" or "Power" in measurand:
                                    self.transactions[tid]["max_power_w"] = max(self.transactions[tid]["max_power_w"], val)
                                    self.transactions[tid]["current_power"] = val
                                    extra_data["power"] = val
                                if unit == "Wh" or "Energy" in measurand:
                                    self.transactions[tid]["energy_wh"] = max(self.transactions[tid]["energy_wh"], val)
                                    extra_data["energy"] = val
                                    
                                    if self.transactions[tid]["first_energy"] is None:
                                        self.transactions[tid]["first_energy"] = val
                                    self.transactions[tid]["last_energy"] = val
                                    
                                if unit == "%" or "SoC" in measurand:
                                    if self.transactions[tid]["first_soc"] is None:
                                        self.transactions[tid]["first_soc"] = val
                                    self.transactions[tid]["last_soc"] = val

                    # StopTransaction
                    if "meterStop" in data:
                         self.transactions[tid]["energy_wh"] = data["meterStop"] # Trust meterStop
                         self.transactions[tid]["last_energy"] = data["meterStop"]
                         extra_data["stop_reason"] = data.get("reason")
                         
                         # Calculate totals
                         if self.transactions[tid]["first_energy"] is not None and self.transactions[tid]["last_energy"] is not None:
                             total_energy = self.transactions[tid]["last_energy"] - self.transactions[tid]["first_energy"]
                             extra_data["total_energy_consumed"] = total_energy
                             self.transactions[tid]["total_energy_consumed"] = total_energy
                             
                         if self.transactions[tid]["first_soc"] is not None and self.transactions[tid]["last_soc"] is not None:
                             extra_data["soc_increase"] = self.transactions[tid]["last_soc"] - self.transactions[tid]["first_soc"]
                             
                         self.transactions[tid]["status"] = "Finished"

            except:
                pass # JSON parse error
