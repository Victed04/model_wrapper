function response = upload_code(version)
% This function is used to upload a model.zip file to the server.
% The version tag is used as a name by the API for the uploaded model code.

%% Matlab model name
model_name = 'LILIPACE_EPS_Model_Wrapper';

%% Set param
info.model_type = 'lilipace_eps';        %% internal model name as handled by the python wrapper
info.model_version = version;            %% model version which dictactes the name to be displayed

%% Change to working directory
currentDir = pwd;
workingDir = "01_applications/01_LILIPACE_energy/";
cd(workingDir);

%% Save json file
s_json = jsonencode(info,PrettyPrint=true);
fileID = fopen(join([info.model_type '.json'], ''),'wt');
fwrite(fileID, s_json);
fclose(fileID);

%% Upload to api
http_url = "http://10.16.2.200:8102/wrapper_model_upload";

if isunix
    command = join(['LD_LIBRARY_PATH="" && /usr/bin/curl -X POST "' http_url '" -F model_zip_file=@' model_name '.zip -F info=@' info.model_type '.json' ], '');
elseif ispc
    command = join(['curl --progress-bar -F "model_zip_file=@' model_name '.zip" -F "info=@' info.model_type '.json" ' http_url],'');
else
    ME = MException('generate_code:OSNotSupported', 'Your operating system is currently not supported');
    throw(ME);
end
disp('Starting upload - progress bar is lying, just be patient.');
response = system(command);

cd(currentDir);

end