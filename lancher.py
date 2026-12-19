import multiprocessing


def main():

    multiprocessing.freeze_support()

    import uvicorn
    from main import app

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8004
    )


if __name__ == "__main__":
    main()