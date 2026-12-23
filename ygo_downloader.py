import argparse
import time

from downloader import download_all, download_new, download_selected

def main():
    parser = argparse.ArgumentParser(description="YGO Card Image Downloader")
    parser.add_argument('-f', '--target-folder', type=str, default=r"C:\ProjectIgnis\pics", help='Directory to save images')
    parser.add_argument('-a', '--download-attempts', type=int, default=3, help='Number of download attempts for each image in case of failure')
    parser.add_argument('-r', '--retry', type=int, default=3, help='Number of download retries (for images that are failed to download after all attempt)')
    parser.add_argument('-n', '--new-only', action='store_true', help='Only download new cards that are not already in the target folder')
    args = parser.parse_args()

    IMAGES_SAVE_LOCATION = args.target_folder
    IMAGES_DOWNLOAD_ATTEMPTS = args.download_attempts
    RETRY = args.retry
    
    
    start = time.time()
    print("Download started!")
    if args.new_only:
        success, failure, failure_images_id = download_new(IMAGES_SAVE_LOCATION, IMAGES_DOWNLOAD_ATTEMPTS)
    else:
        success, failure, failure_images_id = download_all(IMAGES_SAVE_LOCATION, IMAGES_DOWNLOAD_ATTEMPTS)
    with open('result.txt', 'w', encoding='utf-8') as f:
        f.writelines(f"{id} {name}\n" for id, name in failure_images_id)
    end = time.time()
    total_time = (end - start) / 60
    print(f"Downloaded {success} images in {total_time} minutes.\nFailed to download {failure} images.\nFailure card images id are stored to result.txt")

    retry = 0
    while retry < RETRY and failure_images_id:
        print("-----------------------------------")
        print("Retrying to download failed images. Click Ctrl + C to stop")
        retry_start = time.time()
        success, failure, failure_images_id = download_selected(IMAGES_SAVE_LOCATION, IMAGES_DOWNLOAD_ATTEMPTS, failure_images_id)
        with open('result.txt', 'w', encoding='utf-8') as f:
            f.writelines(f"{id} {name}\n" for id, name in failure_images_id)
        retry_time = (time.time() - retry_start) / 60
        print(f"RETRY #{retry + 1}:\nDownloaded {success} images in {retry_time} minutes.\nFailed to download {failure} images.\nFailure card images id are stored to result.txt")
        retry += 1

    
if __name__ == '__main__':
    main()


