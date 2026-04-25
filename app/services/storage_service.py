import os
import logging
from supabase import create_client, Client

logger = logging.getLogger(__name__)

class StorageService:
    def __init__(self):
        self.url = os.getenv('SUPABASE_URL')
        self.key = os.getenv('SUPABASE_KEY')
        self.bucket_name = os.getenv('SUPABASE_BUCKET', 'diagnostic-reports')
        
        if not self.url or not self.key:
            logger.warning("Supabase URL or Key missing. Cloud storage will be disabled.")
            self.client = None
        else:
            try:
                self.client: Client = create_client(self.url, self.key)
            except Exception as e:
                logger.error(f"Failed to initialize Supabase client: {str(e)}")
                self.client = None

    def upload_report(self, file_path, file_name):
        """
        Uploads a file to Supabase Storage and returns the public URL.
        """
        if not self.client:
            print("DEBUG: Supabase Client is MISSING. Check .env")
            logger.error("Upload failed: Supabase client not initialized.")
            return None

        try:
            print(f"DEBUG: Attempting upload to bucket '{self.bucket_name}' for file '{file_name}'")
            with open(file_path, 'rb') as f:
                # Upsert is true to overwrite if same filename exists
                self.client.storage.from_(self.bucket_name).upload(
                    path=file_name,
                    file=f,
                    file_options={"content-type": "application/pdf", "x-upsert": "true"}
                )
            
            # Get public URL
            public_url = self.client.storage.from_(self.bucket_name).get_public_url(file_name)
            
            # Note: in some versions of the library, .get_public_url might return a dictionary or similar
            # If it's not a string, we might need to cast or extract it.
            final_url = str(public_url)
            
            print(f"DEBUG: Supabase Upload SUCCESS. Public URL: {final_url}")
            logger.info(f"File uploaded to Supabase: {final_url}")
            return final_url
            
        except Exception as e:
            print(f"DEBUG: Supabase Upload FAILED: {str(e)}")
            logger.error(f"Supabase upload error: {str(e)}")
            return None
