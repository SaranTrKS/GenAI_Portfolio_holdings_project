// Create constraints for unique identifiers
CREATE CONSTRAINT portfolio_name IF NOT EXISTS FOR (p:Portfolio) REQUIRE p.name IS UNIQUE;
CREATE CONSTRAINT company_ticker IF NOT EXISTS FOR (c:Company) REQUIRE c.ticker IS UNIQUE;
CREATE CONSTRAINT supplier_name IF NOT EXISTS FOR (s:Supplier) REQUIRE s.name IS UNIQUE;
CREATE CONSTRAINT country_name IF NOT EXISTS FOR (c:Country) REQUIRE c.name IS UNIQUE;

// Create indexes for better performance
CREATE INDEX company_sector IF NOT EXISTS FOR (c:Company) ON (c.sector);
CREATE INDEX supplier_country IF NOT EXISTS FOR (s:Supplier) ON (s.country);

// Create Portfolio and Company nodes from holdings.csv
LOAD CSV WITH HEADERS FROM 'file:///holdings.csv' AS row
MERGE (p:Portfolio {name: row.`Portfolio`})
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
MERGE (c)-[r:BELONGS_TO]->(p)
SET r.weight = toFloat(trim(split(row.`Weight in Portfolio (%)`, '%')[0])),
    r.marketValue = toFloat(row.`Market Value (USD)`),
    r.shares = toInteger(row.`Number of Shares`);

// Create Country nodes and relationships from holdings
LOAD CSV WITH HEADERS FROM 'file:///holdings.csv' AS row
MERGE (country:Country {name: row.`Country of Domicile`})
MERGE (c:Company {ticker: row.Ticker})
MERGE (c)-[:DOMICILED_IN]->(country);

// Create Exposure relationships from exposure.csv
LOAD CSV WITH HEADERS FROM 'file:///exposure.csv' AS row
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
    r.endDate = date(row.`Exposure End Date`);

// Create Supply Chain relationships from supply_chain.csv
LOAD CSV WITH HEADERS FROM 'file:///supply_chain.csv' AS row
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

// Create Event Dependencies
LOAD CSV WITH HEADERS FROM 'file:///holdings.csv' AS row
WITH row WHERE row.`Event Dependencies` IS NOT NULL
UNWIND split(row.`Event Dependencies`, ';') AS event
MERGE (e:Event {name: trim(event)})
MERGE (c:Company {ticker: row.Ticker})
MERGE (c)-[r:SENSITIVE_TO]->(e)
SET r.severity = row.`Event Severity Slider`;

// Add geographic coordinates to exposure entities
LOAD CSV WITH HEADERS FROM 'file:///exposure.csv' AS row
MATCH (e:ExposureEntity {name: row.`Exposure Entity`})
WHERE row.`Geo-coordinates` IS NOT NULL AND row.`Geo-coordinates2` IS NOT NULL
SET e.latitude = toFloat(row.`Geo-coordinates`),
    e.longitude = toFloat(row.`Geo-coordinates2`);