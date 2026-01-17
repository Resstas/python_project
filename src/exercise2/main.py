import asyncio
import aiohttp
import aiofiles
import os
from urllib.parse import urlparse
from prettytable import PrettyTable


class ImageDownloader:

    def __init__(self, save_path: str):
        self.save_path = save_path
        self.results = {}
        self.tasks = []

    async def fetch_image(self, session, url: str):
        try:
            headers = {"User-Agent": "Mozilla/5.0"}
            async with session.get(url, headers=headers) as response:
                if response.status != 200:
                    self.results[url] = "Ошибка"
                    return

                content_type = response.headers.get("Content-Type", "")
                if not content_type.startswith("image/"):
                    self.results[url] = "Ошибка"
                    return

                path = urlparse(url).path
                filename = os.path.basename(path)
                if not filename:
                    filename = "image.jpg"

                file_path = os.path.join(self.save_path, filename)

                async with aiofiles.open(file_path, "wb") as f:
                    await f.write(await response.read())

                self.results[url] = "Успех"

        except Exception:
            self.results[url] = "Ошибка"

    async def add_task(self, url: str, session):

        task = asyncio.create_task(self.fetch_image(session, url))
        self.tasks.append(task)

    async def wait_for_all(self):

        if self.tasks:
            await asyncio.gather(*self.tasks)


async def main():

    while True:
        save_path = input("Введите путь для сохранения изображений: ").strip()
        if not save_path:
            print("Путь не может быть пустым.")
            continue
        try:
            os.makedirs(save_path, exist_ok=True)
            test_file = os.path.join(save_path, "test.tmp")
            with open(test_file, "w") as f:
                f.write("ok")
            os.remove(test_file)
            break
        except Exception:
            print("Некорректный путь или нет прав на запись. Повторите ввод.")

    downloader = ImageDownloader(save_path)
    entered_urls = []

    async with aiohttp.ClientSession() as session:
        while True:
            url = input("Введите ссылку на изображение (пустая строка — завершить ввод): ").strip()
            if not url:
                break
            entered_urls.append(url)
            await downloader.add_task(url, session)

        if any(not t.done() for t in downloader.tasks):
            print("Некоторые изображения всё ещё загружаются...")

        await downloader.wait_for_all()

    print("\nСводка об успешных и неуспешных загрузках:\n")
    table = PrettyTable(["Ссылка", "Статус"])
    for url in entered_urls:
        status = downloader.results.get(url, "Ошибка")
        table.add_row([url, status])
    print(table)


if __name__ == "__main__":
    asyncio.run(main())
