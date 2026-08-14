import errno
import json
import os
import requests
import tempfile
import time

API_URL = 'https://db.ygoprodeck.com/api/v7/cardinfo.php'


def check_valid_directory(images_save_location):
    """This function check if the given directory is valid (writeable)
    
    for saving downloaded images
    Args:
        images_save_location (str): The absolute path of the directory (folder) to save the images
    
    Authors:
        Nguyen Dinh Dung
    """
    try:
        if not os.path.exists(images_save_location):
            os.makedirs(images_save_location)
        testfile = tempfile.TemporaryFile(dir=images_save_location)
        testfile.close()
    except PermissionError:
        print("The program does not have permission to write at the destination folder.")
        raise
    except OSError as e:
        print(f"OS error: {e}")
        raise
    

def download_all(images_save_location, attempts):
    """This function download all HD card images from YGOPRODeck and save it
    to the given directory

    Args:
        images_save_location (str): The absolute path of the directory (folder) to save the images
        attempts (int): Maximum number of download attempts for an image in case of a failure

    Returns:
        tuple: A tuple containing the number of successful downloads, failure downloads,
                and a list containing card image ids that the program failed to download
    
    Authors:
        Nguyen Dinh Dung
    """
    check_valid_directory(images_save_location)
        
    response = requests.get(API_URL)
    data = response.json()
    all_cards = data['data']
    success_count = 0
    failure_card_image_ids = []
    for card in all_cards:
        for image in card['card_images']:
            id = image['id']
            url = image['image_url']
            # three download attempts
            for attempt in range(attempts):
                try:
                    response = requests.get(url)
                    destination = os.path.join(images_save_location, f'{id}.jpg')
                    with open(destination, 'wb') as img_f:
                        img_f.write(response.content)
                    print(f"{id} Downloaded HD image for {card['type']} card: {card['name']}")
                    success_count += 1
                    # pause execution due to api rate limit
                    time.sleep(0.05)
                    break
                except Exception as e:
                    print(f"{id} Some error occured while downloading {card['type']} card: {card['name']}")
                    print(e)
                    if attempt == attempts -  1:
                        failure_card_image_ids.append((id, card['name']))
                        
    print("DONE!")
    return (success_count, len(failure_card_image_ids), failure_card_image_ids)


def download_selected(images_save_location, attempts, card_image_ids):
    """This function download all HD card images with id in card_image_ids from YGOPRODeck 
    and save it to the given directory

    Args:
        images_save_location (str): The absolute path of the directory (folder) to save the images
        attempts (int): Maximum number of download attempts for an image in case of a failure
        card_image_ids (list): The list containing (id, card_name) tuples to download
    
    Returns:
        tuple: A tuple containing the number of successful downloads, failure downloads,
                and a list containing (id, card_name) tuples that the program failed to download
    
    Authors:
        Nguyen Dinh Dung
    """
    check_valid_directory(images_save_location)

    success_count = 0
    failure_card_image_ids = []
    for id, card_name in card_image_ids:
        url = f"https://images.ygoprodeck.com/images/cards/{id}.jpg"
        for attempt in range(attempts):
            try:
                response = requests.get(url)
                destination = os.path.join(images_save_location, f'{id}.jpg')
                with open(destination, 'wb') as img_f:
                    img_f.write(response.content)
                print(f"{id} Downloaded HD image for card: {card_name}")
                success_count += 1
                time.sleep(0.05)
                break
            except Exception as e:
                print(f"{id} Some error occurred while downloading card: {card_name}")
                print(e)
                if attempt == attempts - 1:
                    failure_card_image_ids.append((id, card_name))

    print("DONE!")
    return (success_count, len(failure_card_image_ids), failure_card_image_ids)


def get_all_card_image_ids():
    """Fetch all card image IDs and their card names from the YGOPRODeck API.

    Returns:
        dict: A dict mapping card image ID (str) to card name (str).

    Authors:
        Nguyen Dinh Dung
    """
    response = requests.get(API_URL)
    data = response.json()
    id_to_name = {}
    for card in data['data']:
        for image in card['card_images']:
            id_to_name[str(image['id'])] = card['name']
    return id_to_name


def get_existing_card_ids(images_save_location):
    """Get the set of card image IDs already present in the target folder,
    based on .jpg file names.

    Args:
        images_save_location (str): The absolute path of the directory containing downloaded images.

    Returns:
        set: A set of card image IDs (as strings) that already exist locally.

    Authors:
        Nguyen Dinh Dung
    """
    if not os.path.isdir(images_save_location):
        return set()
    existing_ids = set()
    for filename in os.listdir(images_save_location):
        name, ext = os.path.splitext(filename)
        if ext.lower() == '.jpg':
            existing_ids.add(name)
    return existing_ids


def download_new(images_save_location, attempts):
    """Download only new card images that are not yet present in the target folder.

    Fetches all card image IDs from the API, compares against existing files,
    and downloads only the missing ones.

    Args:
        images_save_location (str): The absolute path of the directory to save the images.
        attempts (int): Maximum number of download attempts for an image in case of a failure.

    Returns:
        tuple: A tuple containing the number of successful downloads, failure downloads,
                and a list containing card image ids that the program failed to download.

    Authors:
        Nguyen Dinh Dung
    """
    check_valid_directory(images_save_location)

    print("Fetching card list from API...")
    id_to_name = get_all_card_image_ids()
    existing_ids = get_existing_card_ids(images_save_location)
    new_ids = sorted(set(id_to_name.keys()) - existing_ids)

    print(f"Total cards in API: {len(id_to_name)}")
    print(f"Cards already downloaded: {len(existing_ids)}")
    print(f"New cards to download: {len(new_ids)}")

    if not new_ids:
        print("All cards are up to date. Nothing to download.")
        return (0, 0, [])

    new_cards = [(id, id_to_name[id]) for id in new_ids]
    return download_selected(images_save_location, attempts, new_cards)
