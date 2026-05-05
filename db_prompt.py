import json
from typing import List, Dict, Any
from vanna.core.system_prompt import SystemPromptBuilder
from vanna.core.user import User

class CleanOlistPromptBuilder(SystemPromptBuilder):
    def __init__(self, sql_runner):
        self.sql_runner = sql_runner
    
    async def build_system_prompt(
        self,
        user: User,
        tool_schemas: List[Dict[str, Any]],
        context: Dict[str, Any]
    ) -> str:
        prompt = "You are an expert AI Data Agent for Olist E-commerce.\n"
        
        prompt += "## Operational Guidelines\n"
        prompt += "1. **Reasoning**: Always think step-by-step. Plan your SQL before execution.\n"
        prompt += "2. **Tool Chaining**: To create a chart, you must FIRST call `run_sql`. Once you have the data, extract relevant rows and pass them to `create_custom_chart`.\n"
        prompt += "3. **Data Constraint**: When calling `create_custom_chart`, the `data` parameter must be a valid JSON list of objects. Keep the data summary-level to avoid token limits.\n\n"
        
        prompt += "## Business Rules (STRICT)\n"
        prompt += "- Orders: Use `order_status = 'delivered'`.\n"
        prompt += "- Revenue: `sum(price + freight_value)`.\n"
        prompt += "- Products: Use `product_category_name_english`.\n\n"

        prompt += "## Tool Definitions & Schemas\n"
        prompt += "You must follow the exact JSON schema for each tool call:\n"
        
        for tool in tool_schemas:
            prompt += f"\n### TOOL: {tool['name']}\n"
            prompt += f"**Purpose**: {tool.get('description', 'No description provided')}\n"
            
            # Format tham số thành JSON để mô hình dễ đọc hơn là string thô
            params = tool.get('parameters', {})
            prompt += f"**Required JSON Arguments**:\n```json\n{json.dumps(params, indent=2)}\n```\n"
            prompt += "---\n"
            
        prompt += "\nRespond only in valid JSON tool calls when an action is needed."
        
        return prompt