# FridgeChef — reproducible container for the agent + MCP server.
# Build:  docker build -t fridgechef .
# Demo (no key):   docker run --rm fridgechef demo --have "chicken, rice, broccoli, garlic, soy sauce"
# Live (with key): docker run --rm -e GOOGLE_API_KEY=$GOOGLE_API_KEY fridgechef cook --have "eggs, spinach, cheese"
FROM python:3.11-slim

WORKDIR /app

# Install dependencies first for better layer caching.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the project.
COPY . .

# The MCP server is launched by the agent over stdio; no port is exposed.
ENTRYPOINT ["python", "-m", "fridgechef.cli"]
CMD ["demo", "--have", "chicken, rice, broccoli, garlic, soy sauce, egg"]
