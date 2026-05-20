# **Zabbix S3 Multi-Profile Monitoring Guide**

This guide explains how to set up dynamic S3 bucket monitoring in Zabbix using Low-Level Discovery (LLD). It uses a single Python script and a single .s3cfg file to securely monitor multiple Ceph/AWS tenants without exposing credentials in the Zabbix UI.

## **Step 1: Server Preparation**

You need to place the Python script and your configuration file on the Zabbix Server (or Zabbix Proxy, if you are using one to monitor your storage).

**1\. Create the Config File**

Create the configuration file at /etc/zabbix/.s3cfg and add your profiles.

\[default\]  
access\_key \= 3a20425f1519...  
secret\_key \= 49dd3ff3bb72...  
host\_base \= s3.sto1.safedc.net  
use\_https \= True

\[tenant\_b\]  
access\_key \= NEW\_ACCESS\_KEY...  
secret\_key \= NEW\_SECRET\_KEY...  
host\_base \= s3.sto2.safedc.net  
use\_https \= True

**2\. Secure the Config File**

Zabbix needs to read this file, but no one else should.

chown zabbix:zabbix /etc/zabbix/.s3cfg  
chmod 400 /etc/zabbix/.s3cfg

**3\. Install the Script**

Save the zabbix\_s3\_monitor.py script into your Zabbix ExternalScripts directory (usually /usr/lib/zabbix/externalscripts/).

chown zabbix:zabbix /usr/lib/zabbix/externalscripts/zabbix\_s3\_monitor.py  
chmod \+x /usr/lib/zabbix/externalscripts/zabbix\_s3\_monitor.py

**4\. Install Dependencies**

Ensure the Zabbix server has the AWS SDK for Python installed.

pip3 install boto3 configparser

## **Step 2: Create the Generic Zabbix Template**

We will create one master template that dynamically accepts the profile name.

1. Log into your Zabbix Web UI.  
2. Go to **Data collection** \-\> **Templates** (or Configuration \-\> Templates in older versions).  
3. Click **Create template**.  
   * **Template name:** Template Ceph S3 Buckets  
   * **Template groups:** Templates/Storage (or any group you prefer).  
4. Go to the **Macros** tab of this new template.  
   * Add a new macro: {$S3\_PROFILE}  
   * Value: default  
   * Description: The profile name in /etc/zabbix/.s3cfg to use for this host.  
5. Click **Add** to save the template.

## **Step 3: Create the Discovery Rule**

This rule tells Zabbix to run the script and find all the buckets automatically.

1. Open your new Template Ceph S3 Buckets.  
2. Go to **Discovery rules** and click **Create discovery rule**.  
3. Fill in the following:  
   * **Name:** S3 Bucket Discovery  
   * **Type:** External check  
   * **Key:** zabbix\_s3\_monitor.py\["discover","{$S3\_PROFILE}"\]  
   * **Update interval:** 1h *(Buckets are rarely created/deleted, so once an hour is efficient).*  
4. Click **Add**.

## **Step 4: Create Item Prototypes**

Now we tell Zabbix what to monitor for every bucket it discovers.

1. Click on **Item prototypes** inside your new Discovery Rule.  
2. Click **Create item prototype**.

**Prototype 1: Total Size**

* **Name:** Bucket {\#BUCKETNAME}: Total Size  
* **Type:** External check  
* **Key:** zabbix\_s3\_monitor.py\["size","{\#BUCKETNAME}","{$S3\_PROFILE}"\]  
* **Type of information:** Numeric (unsigned)  
* **Units:** B *(Zabbix will automatically format this into MB/GB/TB)*  
* **Update interval:** 15m  
* Click **Add**.

**Prototype 2: Object Count**

* Click **Create item prototype** again.  
* **Name:** Bucket {\#BUCKETNAME}: Object Count  
* **Type:** External check  
* **Key:** zabbix\_s3\_monitor.py\["count","{\#BUCKETNAME}","{$S3\_PROFILE}"\]  
* **Type of information:** Numeric (unsigned)  
* **Update interval:** 15m  
* Click **Add**.

## **Step 5: Assign to Hosts and Use Multiple Profiles**

Now the setup is completely generic and reusable\! Here is how you monitor different tenants.

**Monitoring Tenant A (The Default):**

1. Go to **Data collection** \-\> **Hosts**.  
2. Create a host named Ceph Cluster A.  
3. Link the Template Ceph S3 Buckets template.  
4. *Because the template defaults to {$S3\_PROFILE} \= default, you don't have to do anything else. It will start monitoring Tenant A immediately.*

**Monitoring Tenant B:**

1. Create another host named Ceph Cluster B.  
2. Link the Template Ceph S3 Buckets template.  
3. Go to the **Macros** tab for this specific host.  
4. Click **Inherited and host macros**.  
5. Find {$S3\_PROFILE}, click **Change**, and type: tenant\_b  
6. Click **Update** to save the host.

**What happens next?**

Zabbix will execute zabbix\_s3\_monitor.py\["discover", "tenant\_b"\]. The script will read only the \[tenant\_b\] section of your .s3cfg file, discover those specific buckets, and start graphing their sizes\!