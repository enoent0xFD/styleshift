# StyleShift

**Virtual Try-On API powered by AI**

StyleShift is a serverless API that allows users to virtually try on clothes. It leverages the multimodal capabilities of Google's Gemini 2.5 Flash model (via OpenRouter) to generate realistic images of a person wearing a specific garment.

## Features

-   **AI-Powered Virtual Try-On**: Generates high-quality try-on images using Gemini 2.5 Flash.
-   **Serverless Architecture**: Built on AWS Lambda and API Gateway for automatic scaling and cost-efficiency.
-   **Asynchronous Processing**: Uses a job-based pattern with DynamoDB to handle long-running AI generation tasks.
-   **Secure Storage**: Images are securely stored in Amazon S3 with lifecycle policies to automatically clean up old data.
-   **Hexagonal Architecture**: Clean, testable, and maintainable code structure separating domain logic from external adapters.

## Architecture

The project follows **Hexagonal Architecture (Ports & Adapters)** to decouple the core business logic from external dependencies.

### Directory Structure

```
src/
├── domain/         # Core business logic (Models, Services, Exceptions)
├── ports/          # Interfaces (Ports) for Inbound/Outbound communication
├── adapters/       # Implementations of Ports (DynamoDB, S3, Gemini, API)
└── entrypoints/    # Application entry points (FastAPI, Lambda Handler)
```

### Tech Stack

-   **Language**: Python 3.12
-   **Framework**: FastAPI (HTTP Interface)
-   **Serverless Adapter**: Mangum
-   **AI Provider**: OpenRouter (Gemini 2.5 Flash)
-   **Infrastructure**: AWS SAM (Serverless Application Model)
    -   AWS Lambda
    -   Amazon API Gateway (HTTP API)
    -   Amazon DynamoDB
    -   Amazon S3

## Prerequisites

Ensure you have the following tools installed:

-   [mise](https://mise.jdx.dev/) (for managing tools and environment variables)
-   [uv](https://github.com/astral-sh/uv) (for fast Python dependency management)
-   [AWS CLI](https://aws.amazon.com/cli/) (configured with your credentials)
-   [AWS SAM CLI](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html) (for building and deploying)
-   **OpenRouter API Key**: Get one from [OpenRouter](https://openrouter.ai/).

## Installation & Setup

1.  **Clone the repository:**

    ```bash
    git clone <repository-url>
    cd styleshift
    ```

2.  **Install dependencies:**

    ```bash
    make setup
    ```
    This runs `mise install` and `uv sync` to set up your Python environment.

3.  **Configure Environment Variables:**

    Copy the example environment file:
    ```bash
    cp .env.example .env
    ```
    Edit `.env` and add your OpenRouter API Key:
    ```ini
    OPENROUTER_API_KEY=sk-or-v1-...
    ```

## Local Development

You can run the API locally for development and testing.

-   **Start the Development Server:**

    ```bash
    make dev
    ```
    The API will be available at `http://0.0.0.0:8000`.
    Interactive docs: `http://0.0.0.0:8000/docs`

-   **Run Tests:**

    ```bash
    make test
    ```

-   **Type Checking:**

    ```bash
    make typecheck
    ```

## API Usage

### 1. Generate Try-On Image

Upload a photo of a person and a garment to start a generation job.

**Endpoint**: `POST /generate`

**Request (multipart/form-data)**:
-   `person_image`: (File) Photo of the person.
-   `garment_image`: (File) Photo of the garment.
-   `garment_type`: (String) Type of garment (e.g., "top", "dress", "t-shirt").

**Response**:
```json
{
  "request_id": "123e4567-e89b-12d3-a456-426614174000",
  "status": "PENDING",
  "result_image_url": null,
  "error_message": null
}
```

### 2. Check Job Status

Poll this endpoint to check if the generation is complete.

**Endpoint**: `GET /status/{request_id}`

**Response (Success)**:
```json
{
  "request_id": "123e4567-e89b-12d3-a456-426614174000",
  "status": "COMPLETED",
  "result_image_url": "https://styleshift-images-dev-....s3.amazonaws.com/results/...",
  "processing_time_ms": 4500
}
```

## Deployment

The project is deployed using AWS SAM.

### Deploy to Development

```bash
make deploy-dev
```
This will build the application and deploy it to the `dev` environment. You will be prompted to confirm the changes.

### Deploy to Production

```bash
make deploy-prod
```

### View Logs

To tail the logs of the deployed Lambda function:

```bash
make logs
```

## License

[MIT License](LICENSE)
