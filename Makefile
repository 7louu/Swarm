ngrock-docker:
	docker-compose up ngrok -d
ngrok-url:
	@echo "Fetching ngrok URL..."
	@curl --silent http://localhost:4040/api/tunnels | jq -r '.tunnels[0].public_url'
dev:
	uvicorn swarm.api.routes.main:app --host 0.0.0.0 --port 8000
