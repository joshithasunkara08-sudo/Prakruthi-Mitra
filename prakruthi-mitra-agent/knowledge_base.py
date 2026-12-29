import os
import chromadb
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()


class AgriKnowledgeBase:
    def __init__(self, db_path: str = "./chroma_agri_db"):
        self.embed_client = OpenAI(
            api_key=os.getenv("SARVAM_API_KEY"),
            base_url="https://api.sarvam.ai/v2",
        )
        self.client = chromadb.PersistentClient(path=db_path)
        self.collection = self.client.get_or_create_collection(name="natural_farming")

    def _get_embeddings(self, texts: list[str]) -> list[list[float]]:
        response = self.embed_client.embeddings.create(
            model="embeddinggemma-2",
            input=texts,
        )
        return [item.embedding for item in response.data]

    def ingest_defaults(self):
        if self.collection.count() > 0:
            return
        docs = [
            # Soil Health and Fertility
            "Ghanajeevamrutham (Solid Soil Enricher): Mix 100 kg fresh cow dung, 2 kg jaggery, 2 kg pulse flour, and a handful of fertile soil. Add a small quantity of cow urine to achieve a crumbly consistency. Dry in shade for 48 hours. Apply around plant roots or broadcast in fields to improve microbial activity and soil fertility.",

            "Panchagavya (Plant Growth Promoter): Mix 5 kg cow dung, 3 L cow urine, 2 L cow milk, 2 L curd, and 1 kg ghee. Ferment with regular stirring for several days according to a locally validated protocol. Dilute approximately 30 ml in 1 L water for a small-area trial before spraying. It is traditionally used to support plant growth.",

            "Amritpani (Soil Fertility Enhancer): Mix 10 kg cow dung, 500 g honey or jaggery, and 250 g ghee. Dilute the mixture in water and apply near plant roots or to the soil. Traditionally used in natural farming to support soil biological activity.",

            "Matka Khad (Pot Manure): Fill an earthen pot with cow dung, cow urine, jaggery, pulse flour, and water. Cover loosely and allow fermentation in shade. Stir periodically and apply the filtered liquid in small quantities around plants as a supplementary soil input.",

            "Vermicompost (Organic Nutrient Source): Prepare a shaded compost bed using partially decomposed crop residues and animal manure. Introduce suitable earthworms and maintain moisture without waterlogging. Harvest the dark, granular compost after decomposition and apply according to crop nutrient requirements.",

            # Seed Treatment
            "Trichoderma Seed Treatment (Fungal Disease Management): Treat seeds with a crop-appropriate quantity of registered Trichoderma formulation. Coat seeds uniformly and dry in shade before sowing. Follow the product label for dosage and compatibility with other seed treatments.",

            "Azospirillum Seed Treatment (Nitrogen Support): Treat seeds with an appropriate Azospirillum biofertilizer formulation. Use the dosage recommended on the product label, coat seeds uniformly, and shade-dry before sowing. This beneficial bacterium can support nitrogen availability, particularly in suitable cereal crops.",

            "Phosphobacteria Seed Treatment (Phosphorus Availability): Coat seeds with a recommended phosphobacteria biofertilizer formulation. Dry seeds in shade and sow promptly. These beneficial microorganisms help mobilize certain forms of soil phosphorus.",

            "Seed Priming (Improved Germination): Soak seeds in clean water for a crop-specific duration, drain excess water, and shade-dry until suitable for sowing. Avoid excessive soaking because it may reduce seed viability. Follow crop-specific recommendations.",

            # Pest Management
            "Dashaparni Ark (Botanical Pest Management): Prepare a traditional botanical extract using leaves from locally available bitter and aromatic plants such as neem, custard apple, papaya, and pongamia. Ferment or extract according to a locally validated agricultural extension recipe, filter, and test on a few plants before wider application.",

            "Brahmastra (Botanical Pest Management): Prepare a traditional botanical extract using selected locally available pest-repellent leaves and cow urine, following a validated regional recipe. Filter carefully and conduct a small phytotoxicity test before spraying. Avoid assuming effectiveness against every pest species.",

            "Chilli-Garlic Extract (Insect Repellent): Crush fresh green chilies and garlic, extract in water, and filter thoroughly. Prepare a low-concentration test mixture and spray a few plants first. Use protective gloves and eye protection while preparing and applying the extract.",

            "Neem Seed Kernel Extract (NSKE): Crush mature neem seeds, remove unwanted fibrous material, and soak the kernels in water. Filter through a fine cloth and apply promptly using a crop-appropriate concentration recommended by agricultural extension services. It is traditionally used against several insect pests.",

            "Yellow Sticky Traps (Whitefly and Aphid Monitoring): Install yellow sticky cards slightly above the crop canopy. Inspect them regularly to monitor whiteflies, aphids, and other flying insects. Replace traps when surfaces become covered with insects or dust. Use trap counts to guide integrated pest management decisions.",

            "Pheromone Traps (Moth Pest Monitoring): Install species-specific pheromone traps in the field at recommended densities. Inspect traps regularly and record moth captures. Use the observations to identify pest population trends and support timely integrated pest management.",

            # Weed and Water Management
            "Acchadana with Live Mulch (Soil Moisture Conservation): Grow suitable low-growing legumes between crop rows. Maintain sufficient ground cover while avoiding excessive competition with the main crop. Live mulch protects the soil surface, reduces erosion, and contributes organic matter.",

            "Drip Irrigation (Water Conservation): Deliver water directly to the root zone through a network of pipes and emitters. Schedule irrigation based on soil moisture, crop growth stage, and local weather conditions. Inspect emitters regularly to prevent clogging and uneven water distribution.",

            "Farm Pond (Rainwater Harvesting): Construct a farm pond at a suitable low-lying location with appropriate soil and water-holding characteristics. Collect seasonal runoff, reduce field erosion, and store water for supplemental irrigation. Follow local engineering guidance for embankment safety.",

            # Composting and Soil Conservation
            "NADEP Composting (Organic Waste Recycling): Construct a ventilated brick tank and fill it in layers with chopped crop residues, animal dung slurry, and fine soil. Maintain adequate moisture and cover the structure. Allow decomposition until the material becomes dark and crumbly before field application.",

            "Crop Residue Composting (Organic Matter Recycling): Collect crop residues, chop them into smaller pieces, and arrange them in layers with animal manure and soil. Maintain moisture and turn periodically to support aerobic decomposition. Apply mature compost to fields as part of an integrated nutrient management plan."
        ]

        metadatas = [
            {"topic": "soil_health", "input": "Ghanajeevamrutham"},
            {"topic": "plant_growth", "input": "Panchagavya"},
            {"topic": "soil_health", "input": "Amritpani"},
            {"topic": "soil_health", "input": "Matka Khad"},
            {"topic": "soil_health", "input": "Vermicompost"},

            {"topic": "seed_treatment", "input": "Trichoderma"},
            {"topic": "seed_treatment", "input": "Azospirillum"},
            {"topic": "seed_treatment", "input": "Phosphobacteria"},
            {"topic": "seed_treatment", "input": "Seed Priming"},

            {"topic": "pest_management", "input": "Dashaparni Ark"},
            {"topic": "pest_management", "input": "Brahmastra"},
            {"topic": "pest_management", "input": "Chilli-Garlic Extract"},
            {"topic": "pest_management", "input": "Neem Seed Kernel Extract"},
            {"topic": "pest_management", "input": "Yellow Sticky Traps"},
            {"topic": "pest_management", "input": "Pheromone Traps"},

            {"topic": "water_conservation", "input": "Live Mulch"},
            {"topic": "water_conservation", "input": "Drip Irrigation"},
            {"topic": "water_conservation", "input": "Farm Pond"},

            {"topic": "composting", "input": "NADEP Composting"},
            {"topic": "composting", "input": "Crop Residue Composting"},
        ]
        prefixed_docs = [f"title: none | text: {doc}" for doc in docs]
        embeddings = self._get_embeddings(prefixed_docs)

        self.collection.add(
            documents=docs,
            embeddings=embeddings,
            metadatas=metadatas,
            ids=[f"nf_{i}" for i in range(len(docs))],
        )

    def query(self, query_text: str, k: int = 3) -> str:
        self.ingest_defaults()
        if self.collection.count() == 0:
            return ""
        query_emb = self._get_embeddings([f"task: search result | query: {query_text}"])
        results = self.collection.query(query_embeddings=query_emb, n_results=min(k, self.collection.count()))
        docs = (results.get("documents") or [[]])[0]
        return "\n".join(f"- {doc}" for doc in docs)


_kb_instance: AgriKnowledgeBase | None = None


def search_knowledge(query: str, k: int = 3) -> str:
    """Module-level RAG helper imported by server.py."""
    global _kb_instance
    if _kb_instance is None:
        _kb_instance = AgriKnowledgeBase()
    return _kb_instance.query(query, k=k)