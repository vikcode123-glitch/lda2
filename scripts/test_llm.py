from app.llm.gateway import get_model


def main():

    model = get_model()

    print("Model:", type(model).__name__)

    response = model.invoke(
        "Explain FastAPI in one sentence."
    )

    print("Response:", response.text)


if __name__ == "__main__":

    main()