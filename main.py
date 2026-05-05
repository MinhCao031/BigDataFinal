import pandas as pd
import io
from typing import List, Dict, Any, Type
from pydantic import BaseModel, Field

from vanna import Agent, AgentConfig
from vanna.servers.fastapi import VannaFastAPIServer
from vanna.core.registry import ToolRegistry
from vanna.core.user import UserResolver, User, RequestContext
from vanna.core.tool import Tool, ToolContext, ToolResult
from vanna.components import UiComponent, SimpleTextComponent, ChartComponent

from vanna.tools import RunSqlTool, VisualizeDataTool
from vanna.tools.agent_memory import SaveQuestionToolArgsTool, SearchSavedCorrectToolUsesTool

from vanna.integrations.sqlite import SqliteRunner
from vanna.integrations.local.agent_memory import DemoAgentMemory
from vanna.integrations.openai import OpenAILlmService
from vanna.integrations.local import LocalFileSystem

from db_prompt import OlistSchemaAwarePromptBuilder
from chroma_tool import ChromaSearchTool, build_chroma_collection
from chroma_knowledge import OLIST_KNOWLEDGE_DOCS, OLIST_KNOWLEDGE_METADATAS

# ==========================================
# 1. THIẾT LẬP LLM & DATABASE
# ==========================================
# Sử dụng giao thức OpenAI cho Gemini để Routing Tool ổn định nhất
from vanna.integrations.google import GeminiLlmService
GEMINI_API_KEY = "AIzaSyBexxswnp_hIap_j98DzRymTzHKgmb0yV4"
GEMINI_API_KEY = "AIzaSyA2gpmrXuvjMN4wrZc1FOHcq_r-VqB9irw"
MODEL_NAME = "gemini-2.5-flash"  


llm = GeminiLlmService(
    model=MODEL_NAME,
    api_key=GEMINI_API_KEY  
)

my_sqlite_runner = SqliteRunner(database_path=r".\olist.sqlite")

# ==========================================
# 2. SMART SQL TOOL 
# ==========================================
class SmartOlistSqlTool(RunSqlTool):
    @property
    def description(self) -> str:
        base_desc = super().description
        return base_desc + """
        \nCRITICAL BUSINESS RULES FOR OLIST:
        - Valid Orders: `order_status = 'delivered'`
        - Revenue: `sum(price + freight_value)`
        - Category Name: `product_category_name_english`
        
        DATABASE SCHEMA HINTS:
        - `orders`: Contains order_purchase_timestamp (use strftime('%Y-%m', date) for monthly time series).
        - `order_items`: Contains price, freight_value.
        - `products`: Contains product_weight_g, product_length_cm, etc.
        
        STRICT RULES:
        - SCATTER PLOT: If the user asks for a scatter plot or correlation, you MUST append `LIMIT 500` to your SQL.
        """
    
    async def execute(self, context: ToolContext, args: BaseModel) -> ToolResult:
        result = await super().execute(context, args)
        
        # Extract and display the SQL query
        sql_query = getattr(args, 'sql', None)
        if sql_query:
            result.result_for_llm = f"```sql\n{sql_query}\n```\n\n{result.result_for_llm}"
            print(f"Executed SQL Query:\n{sql_query}\n")
        
        if result.success:
            result.result_for_llm += "\nCRITICAL: To see a chart, call 'create_custom_chart' using the data points returned above."
        return result

# ==========================================
# 3. CUSTOM CHART TOOL (Theo cấu trúc image_2b839b.png)
# ==========================================
# ==========================================
# 3. CUSTOM CHART TOOL
# ==========================================
class ChartArgs(BaseModel):
    data: List[Dict[str, Any]]
    x_field: str  
    y_field: str  
    chart_type: str = "bar"

    class Config:
        extra = 'ignore'

class CustomChartTool(Tool[ChartArgs]):
    @property
    def name(self) -> str:
        return "create_custom_chart"
    
    @property
    def description(self) -> str:
        # CHUYỂN LUẬT VẼ CHART VÀO ĐÂY ĐỂ TIẾT KIỆM SYSTEM PROMPT
        return """Create an interactive chart from JSON data. 
        CHART TYPE RULES:
        - 'line': For time series (trends over months/days) or continuous data.
        - 'scatter': For correlation between two numeric fields (e.g., price vs freight). 
        - 'pie': For market share or distribution proportions.
        - 'bar': For ranking or category comparison.
        Ensure data is summary-level."""
    
    def get_args_schema(self):
        return ChartArgs
    
    async def execute(self, context: ToolContext, args: ChartArgs) -> ToolResult:
        try:
            x_data = [row[args.x_field] for row in args.data]
            y_data = [row[args.y_field] for row in args.data]
            title_text = f"{args.y_field} by {args.x_field}"

            # 1. Logic vẽ biểu đồ
            if args.chart_type.lower() == 'pie':
                spec = {
                    'data': [{'labels': x_data, 'values': y_data, 'type': 'pie', 'hole': 0.4}],
                    'layout': {'title': title_text}
                }
            elif args.chart_type.lower() == 'scatter':
                spec = {
                    'data': [{'x': x_data, 'y': y_data, 'mode': 'markers', 'type': 'scatter'}],
                    'layout': {
                        'title': title_text,
                        'xaxis': {'title': args.x_field},
                        'yaxis': {'title': args.y_field}
                    }
                }
            else:
                spec = {
                    'data': [{'x': x_data, 'y': y_data, 'type': args.chart_type}],
                    'layout': {
                        'title': title_text,
                        'xaxis': {'title': args.x_field},
                        'yaxis': {'title': args.y_field}
                    }
                }
            
            # 2. KHỞI TẠO COMPONENT 
            chart = ChartComponent(
                type="chart",           
                chart_type="plotly",    
                data=spec,              
                title=title_text
            )
            
            return ToolResult(
                success=True,
                result_for_llm=f"Successfully created {args.chart_type} chart.",
                ui_component=UiComponent(
                    rich_component=chart,
                    simple_component=SimpleTextComponent(text=f"Generated {args.chart_type} chart")
                )
            )
        except Exception as e:
            return ToolResult(success=False, result_for_llm=f"Error: {str(e)}", error=str(e))

# ==========================================
# 3. CHUẨN BỊ CHROMADB KNOWLEDGE BASE
# ==========================================
print("📦 Đang khởi tạo ChromaDB knowledge base...")

chroma_collection = build_chroma_collection(
    docs=OLIST_KNOWLEDGE_DOCS,
    metadatas=OLIST_KNOWLEDGE_METADATAS,
    collection_name="olist_knowledge",
    persist_directory="./chroma_db",
    embedding_model="all-MiniLM-L6-v2",
)

# ==========================================
# 4. KHAI BÁO CÔNG CỤ & BỘ NHỚ
# ==========================================
class CustomUserResolver(UserResolver):
    async def resolve_user(self, request_context: RequestContext) -> User:
        user_email = request_context.get_cookie('vanna_email')
        if not user_email: return User(id="guest", email="guest", group_memberships=['user'])
        return User(id="user1", email=user_email, group_memberships=['user'])

tools = ToolRegistry()
tools.register_local_tool(SmartOlistSqlTool(sql_runner=my_sqlite_runner), access_groups=['admin', 'user'])

fs = LocalFileSystem()
tools.register_local_tool(CustomChartTool(), access_groups=['admin', 'user'])

# ChromaDB semantic search
tools.register_local_tool(
    ChromaSearchTool(collection=chroma_collection),
    access_groups=['admin', 'user'],
)

# Sử dụng DemoAgentMemory (In-Memory) theo đúng yêu cầu demo
agent_memory = DemoAgentMemory(max_items=2000)
tools.register_local_tool(SaveQuestionToolArgsTool(), access_groups=['admin'])
tools.register_local_tool(SearchSavedCorrectToolUsesTool(), access_groups=['admin', 'user'])

# ==========================================
# 5. TẠO AGENT VÀ CHẠY SERVER
# ==========================================
my_prompt_builder = OlistSchemaAwarePromptBuilder(sql_runner=my_sqlite_runner)

agent = Agent(
    llm_service=llm,
    tool_registry=tools,
    user_resolver=CustomUserResolver(),
    config=AgentConfig(system_prompt_builder=my_prompt_builder),
    agent_memory=agent_memory
)

if __name__ == "__main__":
    print("\n" + "="*50)
    print("🚀 Vanna AI Server (với ChromaDB) đang khởi động tại cổng 8084...")
    print("👉 Hãy mở trình duyệt và truy cập: http://localhost:8084")
    print("🔍 ChromaDB knowledge base: ./chroma_db")
    print("="*50 + "\n")
    server = VannaFastAPIServer(agent)
    server.run(port=8084)