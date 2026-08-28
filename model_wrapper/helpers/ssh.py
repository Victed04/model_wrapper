import paramiko
import time
import logging
import os
import errno
import stat

def get_dir(self, remote_dir, local_dir):
    if not self.exists_remote(remote_dir):
        return

    if not os.path.exists(local_dir):
        os.mkdir(local_dir)

    for filename in self.listdir(remote_dir):
        if stat.S_ISDIR(self.stat(os.path.join(remote_dir, filename)).st_mode):
           self.get_dir(os.path.join(remote_dir, filename), os.path.join(local_dir, filename))
        else:
            if not os.path.isfile(os.path.join(local_dir, filename)):
                self.get(os.path.join(remote_dir, filename), os.path.join(local_dir, filename))

paramiko.SFTPClient.get_dir = get_dir

def exists_remote(self, path):
    try:
        self.stat(path)
    except IOError as e:
        if e.errno == errno.ENOENT:
            return False
        raise
    else:
        return True

paramiko.SFTPClient.exists_remote = exists_remote


def put_dir(self, source, target):
    ''' Uploads the contents of the source directory to the target path. The
        target directory needs to exists. All subdirectories in source are 
        created under target.
    '''
    for item in os.listdir(source):
        if os.path.isfile(os.path.join(source, item)):
            try:
                self.put(os.path.join(source, item), '%s/%s' % (target, item))
            except Exception as e:
                print(f'{os.path.join(source, item)} could not be copied to {os.path.join(target, item)}')
                raise Exception(str(e))
        else:
            self.mkdirs('%s/%s' % (target, item), ignore_existing=True)
            self.put_dir(os.path.join(source, item), '%s/%s' % (target, item))
            
paramiko.SFTPClient.put_dir = put_dir

def mkdir(self, path, mode=511, ignore_existing=False):
    ''' Augments mkdir by adding an option to not fail if the folder exists  '''
    try:
        base_dir = os.path.dirname(path)
        if str(base_dir) != '/':
            self.mkdirs(base_dir, mode=mode, ignore_existing=ignore_existing)
        self.mkdir(path, mode)
    except IOError:
        if ignore_existing:
            pass
        else:
            raise

paramiko.SFTPClient.mkdirs = mkdir




def get_ssh_client(ssh_info, max_retry=20):
    print(f"Getting ssh client as {ssh_info['user']}")
    counter = 0 
    valid = False
    while not valid and counter < max_retry:
        try:
            ssh_client = paramiko.SSHClient()
            ssh_client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            ssh_client.load_host_keys(ssh_info['known_hosts_path'])
            ssh_pkey = paramiko.RSAKey.from_private_key_file(ssh_info['key_path'])
            stat = ssh_client.connect(hostname=ssh_info['hostname'], username=ssh_info['user'], pkey=ssh_pkey, timeout=10)
            return ssh_client
        except Exception as e:
            valid = True
            if 'SSH protocol banner' in str(e):
                valid = False
            elif 'timed out' in str(e):
                valid = False
            else:
                logging.error(f'get_ssh_client: {str(e)}')
                raise Exception(str(e))
        time.sleep(1)
        counter+=1
    return None
        

def get_ssh_cmd_return_retry(cmd, ssh_client = None, disconnect = True, max_retry=2):
    valid = False
    ret_dict = None
    counter=0
    while not valid and counter < max_retry:
        ret_dict = get_ssh_cmd_return(cmd, ssh_client, False)
        
        counter += 1
        if len(ret_dict['stderr']) == 0:
            break
        else:
            valid = True
            for err in ret_dict['stderr']:
                if 'SSH protocol banner' in err:
                    valid = False
                    if ssh_client is not None:
                        ssh_client.close()
                        ssh_client = None
                    time.sleep(1)
                else:
                    logging.error(f'get_ssh_cmd_return_retry: {str(err)}')
    return ret_dict

def get_ssh_cmd_return(cmd, ssh_info = None, ssh_client = None, disconnect = True, timeout=600):
    assert ssh_info is not None or ssh_client is not None, 'No ssh connection information supplied.'
    ret_dict = {}
    try:
        if ssh_client is None:
            ssh_client = get_ssh_client(ssh_info)
        if  ssh_client is not None:
            stdin, stdout, stderr = ssh_client.exec_command(cmd, timeout)
            out = stdout.read()
            err = stderr.read()
            ret_dict = {"stdout": list(filter(None, out.decode('utf-8').replace('\r', '').split('\n'))), 
                        "stderr": list(filter(None, err.decode('utf-8').replace('\r', '').split('\n')))}
            err_msg = "\n".join(ret_dict["stderr"])
            assert len(ret_dict['stderr']) == 0, f'SSH: {err_msg}'
            if disconnect:
                ssh_client.close()
                ssh_client = None
            return ret_dict
        return {"stdout": [], "stderr": ['Could not get ssh client'], 'ErrorMsg': 'Could not get ssh client'}
    except Exception as e:
        ret_dict['ErrorMsg'] = str(e)
        ret_dict["stderr"] =[str(e)]
        if disconnect:
            if ssh_client is not None:
                ssh_client.close()
                ssh_client = None
        return ret_dict

def ssh_put_dir(local_path, remote_path, ssh_info = None, ssh_client = None, disconnect = True):
    assert ssh_info is not None or ssh_client is not None, 'No ssh connection information supplied.'
    if ssh_client is None:
        ssh_client = get_ssh_client(ssh_info)
    if ssh_client is not None:
        ftp_client=ssh_client.open_sftp()
        ftp_client.mkdirs(remote_path, ignore_existing=True)
        ftp_client.put_dir(local_path, remote_path)
        ftp_client.close()
        if disconnect:
            ssh_client.close()

def ssh_get_dir(local_path, remote_path, ssh_info = None, ssh_client = None, disconnect = True):
    assert ssh_info is not None or ssh_client is not None, 'No ssh connection information supplied.'
    if ssh_client is None:
        ssh_client = get_ssh_client(ssh_info)
    if ssh_client is not None:
        ftp_client=ssh_client.open_sftp()
        ftp_client.get_dir(remote_path, local_path)
        ftp_client.close()
        if disconnect:
            ssh_client.close()