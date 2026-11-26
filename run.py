import multiprocessing


def startZara() -> None:
    print("Process 1 (Zara UI) is running.")
    from main import start

    start()


def listenHotword() -> None:
    print("Process 2 (Hotword) is running.")
    from engine.features import hotword

    hotword()


if __name__ == "__main__":
    multiprocessing.freeze_support()
    p1 = multiprocessing.Process(target=startZara)
    p2 = multiprocessing.Process(target=listenHotword)
    p1.start()
    p2.start()
    p1.join()

    if p2.is_alive():
        p2.terminate()
        p2.join()

    print("System stopped.")
