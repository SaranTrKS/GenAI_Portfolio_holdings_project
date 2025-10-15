import os
from neo4j import GraphDatabase
from dotenv import load_dotenv
import logging
from typing import Dict, Any

load_dotenv()

#####
# This script creates a Neo4j knowledge graph from CSV files:
# 1) holdings.csv - Portfolio holdings data
# 2) exposure.csv - Company exposures data
# 3) supply_chain.csv - Supply chain relationships

class Neo4jGraphManager:
    def __init__(self, uri: str, username: str, password: str):
        """Initialize Neo4j connection."""
        self.driver = GraphDatabase.driver(uri, auth=(username, password))
        self.logger = logging.getLogger(__name__)

    def close(self):
        """Close the Neo4j connection."""
        self.driver.close()

    def run_query(self, query: str, parameters: Dict = None) -> None:
        """Execute a Cypher query."""
        try:
            with self.driver.session() as session:
                session.run(query, parameters or {})
                self.logger.info("Query executed successfully")
        except Exception as e:
            self.logger.error(f"Query execution failed: {str(e)}")
            raise

    def build_knowledge_graph(self):
        """Build the initial knowledge graph from CSV files."""
        # Create constraints and indexes
        self.run_query("""
        CREATE CONSTRAINT portfolio_name IF NOT EXISTS FOR (p:Portfolio) REQUIRE p.name IS UNIQUE;
        """)
        self.run_query("""
        CREATE CONSTRAINT company_ticker IF NOT EXISTS FOR (c:Company) REQUIRE c.ticker IS UNIQUE;
        """)
        self.run_query("""
        CREATE CONSTRAINT supplier_name IF NOT EXISTS FOR (s:Supplier) REQUIRE s.name IS UNIQUE;
        """)
        self.run_query("""
        CREATE CONSTRAINT country_name IF NOT EXISTS FOR (c:Country) REQUIRE c.name IS UNIQUE;
        """)
        self.run_query("""
        CREATE INDEX company_sector IF NOT EXISTS FOR (c:Company) ON (c.sector);
        """)

        # Get the base directory for CSV files
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'data'))
        
        # Verify files exist
        files_to_check = ['holdings.csv', 'exposure.csv', 'supply_chain.csv']
        for file in files_to_check:
            file_path = os.path.join(base_dir, file)
            if not os.path.exists(file_path):
                raise FileNotFoundError(f"Required CSV file not found: {file_path}")
            self.logger.info(f"Found CSV file: {file_path}")

        # Create nodes and relationships from holdings.csv
        holdings_path = os.path.join(base_dir, 'holdings.csv').replace('\\', '/')
        self.run_query(f"""
        LOAD CSV WITH HEADERS FROM 'file:///{holdings_path}' AS row
        MERGE (p:Portfolio {name: row.Portfolio})
        MERGE (c:Company {
            ticker: row.Ticker,
            name: row.`Company Name`,
            isin: row.ISIN
        })
        SET c.sector = row.Sector,
            c.industry = row.Industry,
            c.assetClass = row.`Asset Class`,
            c.esgScore = toInteger(row.`ESG Score`),
            c.riskRating = row.`Risk Rating`,
            c.supplyChainCritical = (row.`Supply Chain Critical` = 'Yes')
        MERGE (country:Country {name: row.`Country of Domicile`})
        MERGE (c)-[:DOMICILED_IN]->(country)
        MERGE (c)-[r:BELONGS_TO]->(p)
        SET r.weight = toFloat(trim(split(row.`Weight in Portfolio (%)`, '%')[0])),
            r.marketValue = toFloat(row.`Market Value (USD)`),
            r.shares = toInteger(row.`Number of Shares`);
        """)

        # Create exposure relationships from exposure.csv
        self.run_query("""
        exposure_path = os.path.join(base_dir, 'exposure.csv').replace('\\', '/')
        self.run_query(f"""
        LOAD CSV WITH HEADERS FROM 'file:///{exposure_path}' AS row
        MATCH (c:Company {ticker: row.Ticker})
        MERGE (e:ExposureEntity {
            name: row.`Exposure Entity`,
            type: row.`Exposure Entity Type`
        })
        MERGE (country:Country {name: row.Country})
        MERGE (e)-[:LOCATED_IN]->(country)
        MERGE (c)-[r:HAS_EXPOSURE]->(e)
        SET r.type = row.`Exposure Type`,
            r.severity = row.`Exposure Severity`,
            r.revenueExposure = toFloat(trim(split(row.`% Revenue Exposure`, '%')[0])),
            r.assetExposure = toFloat(trim(split(row.`% Asset Exposure`, '%')[0])),
            r.direction = row.`Exposure Direction`,
            r.probability = row.`Exposure Probability`,
            r.startDate = date(row.`Exposure Start Date`),
            r.endDate = date(row.`Exposure End Date`),
            e.latitude = toFloat(row.`Geo-coordinates`),
            e.longitude = toFloat(row.`Geo-coordinates2`);
        """)

        # Create supply chain relationships from supply_chain.csv
        self.run_query("""
        supply_chain_path = os.path.join(base_dir, 'supply_chain.csv').replace('\\', '/')
        self.run_query(f"""
        LOAD CSV WITH HEADERS FROM 'file:///{supply_chain_path}' AS row
        MATCH (c:Company {ticker: row.Ticker})
        MERGE (supplier:Supplier {
            name: row.`Node Name`,
            role: row.`Node Role`
        })
        MERGE (country:Country {name: row.`Node Country`})
        MERGE (supplier)-[:LOCATED_IN]->(country)
        MERGE (c)-[r:SUPPLY_CHAIN_RELATIONSHIP]->(supplier)
        SET r.tier = row.`Supply Chain Tier`,
            r.riskLevel = row.`Supply Chain Risk`,
            r.status = row.`Relationship Status`,
            r.startDate = date(row.`Relationship Start Date`),
            r.endDate = date(row.`Relationship End Date`),
            supplier.latitude = toFloat(row.`Geo_cordinates_latitude`),
            supplier.longitude = toFloat(row.`Goe_cordinates_longitude`);
        """)

        self.logger.info("Knowledge graph built successfully")



def validate_csv_file(file_path: str) -> bool:
    """Validate that the CSV file exists and has the required headers."""
    if not os.path.exists(file_path):
        return False
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            headers = f.readline().strip().split(',')
            return len(headers) > 0
    except Exception:
        return False

def main():
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    
    # Neo4j connection details (from environment variables)
    NEO4J_URI = os.getenv("NEO4J_URI", "neo4j://localhost:7687")
    NEO4J_USER = os.getenv("NEO4J_USERNAME", "neo4j")
    NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")

    if not NEO4J_PASSWORD:
        raise ValueError("NEO4J_PASSWORD environment variable is required")

    try:
        # Initialize Neo4j manager
        logging.info(f"Connecting to Neo4j at {NEO4J_URI}...")
        graph_manager = Neo4jGraphManager(NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD)
        
        # Build the knowledge graph
        logging.info("Building knowledge graph...")
        graph_manager.build_knowledge_graph()
        logging.info("Knowledge graph built successfully!")
        
    except FileNotFoundError as e:
        logging.error(f"CSV File not found: {str(e)}")
        raise
    except Exception as e:
        logging.error(f"An error occurred: {str(e)}")
        if "ExternalResourceFailed" in str(e):
            logging.error(
                "Neo4j CSV import error. Please ensure:\n"
                "1. All CSV files are in the correct location\n"
                "2. File paths are correct\n"
                "3. Neo4j has permissions to read the files"
            )
        raise
    finally:
        graph_manager.close()

if __name__ == "__main__":
    main()
# 3) Use Azure Open AI to create cypher queries based on our schema and requirement
# 4) execute those queries in neo4j and get the data/results
# 5) Pass the results to LLM for natural language response to our question
#####

# Retrieve Azure OpenAI credentials from environment variables.
azure_endpoint = os.environ.get("AZURE_OPENAI_ENDPOINT")
azure_api_key = os.environ.get("AZURE_OPENAI_API_KEY")
azure_api_version = os.environ.get("AZURE_OPENAI_API_VERSION")  
azure_deployment_name = os.environ.get("AZURE_OPENAI_MODEL_DEPLOYMENT_NAME")

# 1. Connect to your Neo4j instance.
neo4j_uri = "neo4j+s://695946a2.databases.neo4j.io"
neo4j_user = "neo4j"
neo4j_password = "E7JNyRJ_5VKDxp1f122T5z_Lm8JgQVknBD9VKbeCXyI"
driver = GraphDatabase.driver(neo4j_uri, auth=(neo4j_user, neo4j_password))

def run_cypher_query(query: str):
    """Execute a Cypher query and return the results."""
    with driver.session() as session:
        result = session.run(query)
        return [record.data() for record in result]

def clear_graph():
    """Delete all nodes and relationships to avoid duplication errors."""
    clear_query = "MATCH (n) DETACH DELETE n"
    run_cypher_query(clear_query)

def create_portfolio_data(file_path: str = None):
    """Create sample nodes and relationships for a healthcare knowledge graph."""
    create_company_node = """
    LOAD CSV WITH HEADERS FROM 'file:///C:/Saran/GenAIForEng/CapStoneProject/data/holdings.csv' AS row
    MERGE (c:Company {ticker: row.Ticker, isin: row.ISIN})
    SET c.name = row.`Company Name`,
    c.sector = row.Sector,
    c.country = row.`Country of Domicile`,
    c.asset_class = row.`Asset Class`,
    c.esg_score = row.`ESG Score`,
    c.risk_rating = row.`Risk Rating`
    """
    run_cypher_query(create_company_node)

# 2. Initialize the Azure Chat OpenAI LLM using LangChain.
# llm = AzureChatOpenAI(
#     azure_endpoint=azure_endpoint,      # e.g., "https://ey-openai.openai.azure.com/"
#     openai_api_version=azure_api_version,
#     deployment_name=azure_deployment_name,
#     openai_api_key=azure_api_key,
#     temperature=0
# )

def generate_cypher_from_question(question: str) -> str:
    """
    Convert a natural language question into a Cypher query for a healthcare knowledge graph.
    Assumes the graph includes:
      - Patient nodes (e.g., 'John Doe')
      - Doctor nodes (e.g., 'Dr. Smith') with property 'name'
      - Condition nodes (e.g., 'Hypertension')
      - Medication nodes (e.g., 'Lisinopril')
    With relationships:
      - Patients DIAGNOSED_WITH Conditions
      - Doctors TREATS Conditions
      - Medications TREATMENT_FOR Conditions
    """
    prompt = (
        "Convert the following natural language question into a Cypher query "
        "to query a healthcare knowledge graph with nodes for Patient, Doctor, Condition, and Medication. "
        "Note: Doctor nodes have a 'name' property (not 'fullName').\n"
        "Relationships: Patients DIAGNOSED_WITH Conditions, Doctors TREATS Conditions, Medications TREATMENT_FOR Conditions.\n\n"
        f"Question: {question}\n\n"
        "Cypher Query:"
    )
    messages = [{"role": "user", "content": prompt}]
    response = llm.invoke(input=messages)
    print("Raw LLM Response:", response)  # Debug print to view the raw LLM response
    try:
        return response.content.strip()
    except AttributeError:
        return response.strip()

# 3. Main execution: Clear graph, create sample data, then generate and execute the query.
if __name__ == "__main__":
    try:
        clear_graph()
        create_portfolio_data()
        
        # question = "Who treats Hypertension?"
        # print(f"Natural Language Question: {question}\n")
        
        # cypher_query = generate_cypher_from_question(question)
        # print("Generated Cypher Query:")
        # print(cypher_query, "\n")
        
        # results = run_cypher_query(cypher_query)
        # print("Query Results:")
        # print(results)
    except Exception as e:
        print("An error occurred:", e)