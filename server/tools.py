import json

# Maps tool name → departmental agent label shown in the terminal
TOOL_AGENT_MAP = {
    "get_restaurant_metrics": "Food_Beverage_Agent",
    "get_in_house_guests":    "Front_Office_Agent",
    "anonymize_pii":          "Risk_Security_Agent",
    "compliance_check":       "Risk_Security_Agent",
    "generate_flash_promo":   "Sales_Market_Agent",
    "update_pos_system":      "Sales_Market_Agent",
    "get_maintenance_requests": "Maintenance_Agent",
    "create_work_order":      "Maintenance_Agent",
    "post_folio_credit":      "Front_Office_Agent",
    "notify_guest":           "Front_Office_Agent",
}

# OpenAI-compatible function schemas
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_restaurant_metrics",
            "description": "Retrieve current restaurant occupancy metrics including covers, revenue variance, and table availability.",
            "parameters": {
                "type": "object",
                "properties": {
                    "meal_period": {
                        "type": "string",
                        "enum": ["breakfast", "lunch", "dinner"],
                        "description": "Meal period to query"
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_in_house_guests",
            "description": "Retrieve currently checked-in guests with tier and preferences. anonymize_pii MUST be called before this tool.",
            "parameters": {
                "type": "object",
                "properties": {
                    "tier_filter": {
                        "type": "string",
                        "enum": ["all", "VIP", "Platinum", "Gold"],
                        "description": "Filter by loyalty tier"
                    },
                    "exclude_with_reservations": {
                        "type": "boolean",
                        "description": "If true, exclude guests who already have dinner reservations"
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "anonymize_pii",
            "description": "Sanitize guest PII and generate secure hashes for downstream agent use. MUST be called before sharing any guest identity data between agents.",
            "parameters": {
                "type": "object",
                "properties": {
                    "data_type": {
                        "type": "string",
                        "enum": ["guest_manifest", "single_guest"],
                        "description": "Type of data to anonymize"
                    },
                    "room_number": {
                        "type": "string",
                        "description": "Room number — required only when data_type is single_guest"
                    }
                },
                "required": ["data_type"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "compliance_check",
            "description": "Run compliance and regulatory check before executing any marketing campaign, guest communication, or financial transaction.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action_type": {
                        "type": "string",
                        "enum": ["flash_promo", "guest_communication", "folio_credit"],
                        "description": "Type of action to validate"
                    },
                    "max_discount_pct": {
                        "type": "number",
                        "description": "Maximum discount percentage requested (for flash_promo)"
                    }
                },
                "required": ["action_type"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "generate_flash_promo",
            "description": "Generate and arm a flash promotional campaign ready for immediate deployment.",
            "parameters": {
                "type": "object",
                "properties": {
                    "discount_pct": {
                        "type": "number",
                        "description": "Discount percentage (max 20%)"
                    },
                    "valid_until": {
                        "type": "string",
                        "description": "Expiry time in HH:MM format"
                    },
                    "target_segment": {
                        "type": "string",
                        "description": "Description of the target audience"
                    },
                    "outlet": {
                        "type": "string",
                        "description": "Target F&B outlet name"
                    }
                },
                "required": ["discount_pct", "target_segment"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "update_pos_system",
            "description": "Push a promotional campaign to the POS system and trigger push notifications to targeted guests.",
            "parameters": {
                "type": "object",
                "properties": {
                    "campaign_id": {
                        "type": "string",
                        "description": "Campaign identifier"
                    },
                    "ad_copy": {
                        "type": "string",
                        "description": "Promotional message to push to guests"
                    },
                    "guest_hashes": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Anonymized guest hashes to notify"
                    }
                },
                "required": ["campaign_id", "ad_copy"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_maintenance_requests",
            "description": "Retrieve open maintenance requests and active work orders.",
            "parameters": {
                "type": "object",
                "properties": {
                    "area": {
                        "type": "string",
                        "description": "Room number or area to filter (e.g. '402')"
                    },
                    "priority": {
                        "type": "string",
                        "enum": ["all", "High", "Medium", "Low"],
                        "description": "Priority filter"
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_work_order",
            "description": "Create and dispatch a maintenance work order to the engineering team.",
            "parameters": {
                "type": "object",
                "properties": {
                    "room": {
                        "type": "string",
                        "description": "Room number"
                    },
                    "issue_type": {
                        "type": "string",
                        "description": "Category of maintenance issue (e.g. HVAC, plumbing, electrical)"
                    },
                    "priority": {
                        "type": "string",
                        "enum": ["High", "Medium", "Low"],
                        "description": "Priority level"
                    },
                    "description": {
                        "type": "string",
                        "description": "Detailed description of the issue"
                    }
                },
                "required": ["room", "issue_type", "priority"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "post_folio_credit",
            "description": "Apply a service-recovery folio credit to a guest account using their anonymized hash.",
            "parameters": {
                "type": "object",
                "properties": {
                    "guest_hash": {
                        "type": "string",
                        "description": "Anonymized guest identifier hash from anonymize_pii"
                    },
                    "amount_usd": {
                        "type": "number",
                        "description": "Credit amount in USD"
                    },
                    "reason": {
                        "type": "string",
                        "description": "Reason for the service recovery credit"
                    }
                },
                "required": ["guest_hash", "amount_usd", "reason"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "notify_guest",
            "description": "Send a notification to a guest via their preferred channel using their anonymized hash.",
            "parameters": {
                "type": "object",
                "properties": {
                    "guest_hash": {
                        "type": "string",
                        "description": "Anonymized guest identifier hash"
                    },
                    "channel": {
                        "type": "string",
                        "enum": ["push", "sms", "email", "in_app"],
                        "description": "Notification delivery channel"
                    },
                    "message": {
                        "type": "string",
                        "description": "Message content to deliver"
                    }
                },
                "required": ["guest_hash", "channel", "message"]
            }
        }
    }
]


def _get_restaurant_metrics(args: dict) -> dict:
    return {
        "date": "2026-06-05",
        "meal_period": args.get("meal_period", "dinner"),
        "current_covers": 8,
        "total_capacity": 60,
        "occupancy_rate": 0.13,
        "covers_variance_pct": -40,
        "empty_tables": 26,
        "revenue_last_hour_usd": 620,
        "revenue_target_usd": 3200,
        "status": "critically_underperforming"
    }


def _get_in_house_guests(args: dict) -> dict:
    return {
        "total_in_house": 147,
        "vip_guests": 14,
        "guests_without_dinner_reservation": 14,
        "tier_breakdown": {"Platinum": 5, "Gold": 6, "Silver": 3},
        "note": "PII redacted — call anonymize_pii to obtain secure hashes for downstream use"
    }


def _anonymize_pii(args: dict) -> dict:
    is_manifest = args.get("data_type") == "guest_manifest"
    return {
        "status": "sanitized",
        "data_type": args.get("data_type", "guest_manifest"),
        "records_processed": 14 if is_manifest else 1,
        "hashes_generated": (
            [
                "HASH_8832X", "HASH_9912A", "HASH_7741B", "HASH_6623C",
                "HASH_5514D", "HASH_4405E", "HASH_3396F", "HASH_2287G",
                "HASH_1178H", "HASH_0069I", "HASH_9950J", "HASH_8841K",
                "HASH_7732L", "HASH_6623M"
            ] if is_manifest else ["HASH_772A"]
        ),
        "audit_log_id": "AUDIT_20260605_1700",
        "pii_vault_id": "VAULT_SEC_4892",
        "compliance_framework": "ISO-27001 / GDPR"
    }


def _compliance_check(args: dict) -> dict:
    return {
        "action_type": args.get("action_type"),
        "status": "APPROVED",
        "flags": [],
        "max_discount_pct": args.get("max_discount_pct", 20),
        "approved_by": "Risk_Security_Agent",
        "compliance_framework": "ISO-27001 / GDPR-compliant",
        "audit_reference": f"COMP_{(args.get('action_type') or '').upper()}_20260605"
    }


def _generate_flash_promo(args: dict) -> dict:
    discount = args.get("discount_pct", 20)
    until = args.get("valid_until", "19:30")
    outlet = args.get("outlet", "F&B Lounge")
    return {
        "campaign_id": "FB_FLASH_WED_1700",
        "discount_pct": discount,
        "outlet": outlet,
        "valid_until": until,
        "ad_copy": (
            f"Flash Offer: Show this notification for {discount}% off your entire "
            f"check at the {outlet} tonight. Valid until {until}."
        ),
        "target_segment": args.get("target_segment", "in-house VIPs"),
        "status": "armed_ready_to_deploy"
    }


def _update_pos_system(args: dict) -> dict:
    hashes = args.get("guest_hashes", [])
    notified = len(hashes) if hashes else 14
    return {
        "campaign_id": args.get("campaign_id", "FB_FLASH_WED_1700"),
        "status": "live",
        "affected_outlets": ["F&B Lounge", "Bar"],
        "guests_notified": notified,
        "push_notifications_sent": notified,
        "pos_update_timestamp": "2026-06-05T17:00:00Z",
        "projected_revenue_uplift_usd": 1200,
        "projected_cover_increase_pct": 25
    }


def _get_maintenance_requests(args: dict) -> dict:
    area = args.get("area", "402")
    return {
        "requests": [
            {
                "room": area,
                "issue_type": "HVAC",
                "priority": "High",
                "status": "open",
                "reported_at": "2026-06-05T16:45:00Z",
                "guest_complaint": True,
                "description": "Air conditioning non-functional. Room temperature exceeds 80°F."
            }
        ],
        "total_open": 1,
        "high_priority_count": 1
    }


def _create_work_order(args: dict) -> dict:
    return {
        "work_order_id": "WO-4992",
        "room": args.get("room", "402"),
        "issue_type": args.get("issue_type", "HVAC"),
        "priority": args.get("priority", "High"),
        "status": "dispatched",
        "assigned_crew": "Engineering Team Alpha",
        "eta_minutes": 20,
        "created_at": "2026-06-05T17:00:00Z",
        "estimated_completion": "2026-06-05T18:30:00Z"
    }


def _post_folio_credit(args: dict) -> dict:
    return {
        "guest_hash": args.get("guest_hash", "HASH_772A"),
        "credit_amount_usd": args.get("amount_usd", 150),
        "reason": args.get("reason", "Service recovery — HVAC failure"),
        "folio_transaction_id": "FOLIO_TX_20260605_4892",
        "status": "applied",
        "loyalty_tier": "Platinum Lifetime",
        "recovery_package": "Folio credit + suite upgrade offer"
    }


def _notify_guest(args: dict) -> dict:
    return {
        "guest_hash": args.get("guest_hash"),
        "channel": args.get("channel", "push"),
        "message_sent": True,
        "delivery_status": "delivered",
        "timestamp": "2026-06-05T17:01:00Z",
        "message_preview": (args.get("message", ""))[:100]
    }


TOOL_HANDLERS = {
    "get_restaurant_metrics":   _get_restaurant_metrics,
    "get_in_house_guests":      _get_in_house_guests,
    "anonymize_pii":            _anonymize_pii,
    "compliance_check":         _compliance_check,
    "generate_flash_promo":     _generate_flash_promo,
    "update_pos_system":        _update_pos_system,
    "get_maintenance_requests": _get_maintenance_requests,
    "create_work_order":        _create_work_order,
    "post_folio_credit":        _post_folio_credit,
    "notify_guest":             _notify_guest,
}
