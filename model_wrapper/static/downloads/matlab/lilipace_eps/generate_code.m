%% Clean-up
clear;
close("all");

%% Load project
model = 'LILIPACE_EPS_Model_Wrapper';
project        = '01_applications/01_LILIPACE_energy/LILIPACE_energy.prj';
disp("Loading Simulink Project");
proj = simulinkproject(project);

%% Build model for MODEL WRAPPER and LILIPACE
build_model(model, 'model_wrapper');
build_model(model, 'lilipace');

%% Create combined ZIP
if exist("model_wrapper.zip", "file") && exist("lilipace.zip", "file")
    zip("LILIPACE_EPS_Model_Wrapper.zip", {'model_wrapper.zip', 'lilipace.zip'});
    delete("model_wrapper.zip");
    delete("lilipace.zip");
end

%% Close models and project
bdclose('all');
close(proj);

function load_model(model)
    bdclose(model);
    disp("Loading model " + model);
    open_system(model, 'loadonly');

    % add state writer and parameter writer blocks if necessary
    blks = add_or_delete_param_and_state_writers_LILIPACE_test(true, true);
    fBlks = [find_system(model, 'BlockType', 'StateWriter'); ...
        find_system(model, 'BlockType', 'ParameterWriter')];
    idx = ismember(blks, fBlks);
    
    if all(idx)
        disp('all state writers and readers have already been added to the model')
    elseif ~any(idx)
         add_or_delete_param_and_state_writers_LILIPACE_test(false, false);
    else
        error('inconsistent number of state writer and reader found')
    end
end

function build_model(model, customer)
    load_model(model);

    disp("Generating C code for " + customer)

    % Update hardware-specific parameters for parent model
    updateHardwareSettings(model, customer);

    % Generate the Code
    disp("Generating Code");
    slbuild(model, 'GenerateCodeOnly', true);

    % Rename Model wrapper ZIP file
    if strcmp(customer, 'model_wrapper')
        if movefile(strcat(model, '.zip'), 'model_wrapper.zip')
            disp(['ZIP file renamed to: ', 'model_wrapper.zip'])
        else
            disp('Failed to rename ZIP file.')
        end
    end

    % Add custom functions for LILIPACE, and create new ZIP
    if strcmp(customer, 'lilipace')
        add_lilipace_functions(strcat(model, '_ert_rtw'), model);

        % Replace 01_LILIPACE_energy folder within ZIP file
        tmpdir = 'lilipace';
        if ~exist(tmpdir, 'dir')
            mkdir(tmpdir);
        end

        unzip(strcat(model, '.zip'), tmpdir);
        folder_to_replace = fullfile(tmpdir, '01_LILIPACE_energy');
        if exist(folder_to_replace, 'dir')
            rmdir(folder_to_replace, 's');
        end

        copyfile(fullfile([model '_ert_rtw']), folder_to_replace);
        contents = dir(tmpdir);
        subfolders = {contents([contents.isdir] & ~ismember({contents.name}, {'.', '..'})).name};

        currentDir = pwd;
        cd(tmpdir);

        zip(fullfile(currentDir, 'lilipace.zip'), subfolders);
        cd(currentDir);
        rmdir(tmpdir, 's');
        delete(strcat(model, '.zip'));
    end

    % Delete Code folder
    folder_to_delete = fullfile(strcat(model, '_ert_rtw'));
    if exist(folder_to_delete, 'dir')
        disp(['Deleted code folder: ', folder_to_delete])
        rmdir(folder_to_delete, 's');
    end

    bdclose(model);
    rtwdemoclean;
end

function updateHardwareSettings(model, customer)
    % Attach lilipace code gen config to model
    config_name = 'LILIPACE_code_gen_R2023a';
    dictObj = Simulink.data.dictionary.open('common_dict.sldd');
    sec = dictObj.getSection('Configurations');
    entry = sec.getEntry(config_name);
    configset = entry.getValue();
    attachConfigSet(model, configset);
    setActiveConfigSet(model, config_name);

    % Check if the configuration set is a reference and get the referenced configuration set
    cs = getActiveConfigSet(model);
    if isa(cs, 'Simulink.ConfigSetRef')
        cs = getRefConfigSet(cs);
    end
    disp("Using config set: " + cs.name);

    % Don't show Code Generation Report after code generation
    set_param(cs, 'LaunchReport', 'off');

    % Remove Lilipace specific interface requirements when building C-Code
    % for Model Wrapper
    if strcmp(customer, 'model_wrapper')
        set_param(cs, 'CodeInterfacePackaging', 'Nonreusable function');
        set_param(cs, 'RootIOFormat', 'individual arguments');
        set_param(cs, 'GenerateAllocFcn', 'off');
    end

    set_param(cs,"PackageGeneratedCodeAndArtifacts","on");
    set_param(cs, 'ProdHWDeviceType', 'Intel->x86-64 (Linux 64)');
    if isunix
        set_param(cs, 'Toolchain', 'GNU gcc/g++ | gmake (64-bit Linux)');
    elseif ispc
        set_param(cs, 'Toolchain', 'LCC-win64 v2.4.1 | gmake (64-bit Windows)');
    else
        error('generate_code:OSNotSupported', 'Your operating system is currently not supported');
    end
end

function add_lilipace_functions(codeFolder, model)
    function move_files(source, dest)
        files = get_h_and_c_files(source, {});
        cellfun(@(x) movefile(x, dest), files);
    end % end of function
    
    function files = get_h_and_c_files(folder, files)
        f = dir(folder);
        h = {f.name}.';
        idx = cellfun(@(x) ~isempty(regexp(x, '\.(h|c)$', 'ONCE')), h);
        files = [files; fullfile(folder, h(idx))];
        
        idx = [f.isdir].' & ~ismember(h, {'.', '..'});
        if any(idx)
            h = h(idx);
            for ii=1:length(h)
                files = get_h_and_c_files(fullfile(folder, h{ii}), files);
            end
        end
    end % end of function
    
    function str = add_version_info_fcn(str, mdlName, fileName, ...
        existingFcnNames, fcnName)
        % this function inserts a function in the C-code to copy the value of all
        % states from one address to another containing both the same structure
        
        if nargin < 5
            fcnName = ['get' mdlName '_version'];
        end
        
        % check if the provided file is a header file
        if strcmpi(fileName(end-1:end), '.h')
            bIsHeader = true;
        else
            bIsHeader = false;
        end
        
        % add the follwing function
        fcn = ['const char* const ' fcnName '(int* len)'];
        if bIsHeader
            expr = strcat(existingFcnNames, {'(\(|\s+\().*?\);'});  %'LILIPACE_bat_model_terminate\(.*\);'
            [~, idx] = regexp(str, expr);
            idx = max(cell2mat(idx(:)),[],1);

            if idx>=length(str(:)) || isempty(idx)
                warning('The function ''%s'' could not be added to the file %s\n', ...
                    fcnName, fileName)
                return
            end
        
            fcn = [sprintf('\r\n') 'extern ' fcn ';' sprintf('\r\n')];
        else
            expr = strcat(existingFcnNames, {'\(.*}'});
            [~, idx] = regexp(str, expr);
            idx = max(cell2mat(idx(:)),[],1);

            if idx>=length(str(:)) || isempty(idx)
                warning('The function ''%s'' could not be added to the file %s\n', ...
                    fcnName, fileName)
                return
            end
        
            % get the wrapper_version:
            info = Simulink.MDLInfo([mdlName '.slx']);
        
            svnInfo = CheckSVNrepo(fileparts(mfilename("fullpath")));    
        
            if svnInfo.SVNinfo.Code
                rev = '????';
                uuid = '????';
            else
                rev = num2str(svnInfo.RootRevision, '%d');
                uuid = regexp(svnInfo.SVNinfo.Message, ...
                    '(?<=Repository UUID:\s+)[\w-]+', 'match');
                uuid = uuid{1};
            end
        
            lilipace_version = ['model:' mdlName ';version:' info.ModelVersion ...
                ';rep_uuid:' uuid ';revision:' rev];
        
            len_ver = num2str(length(lilipace_version), '%d');
        
            fcn = [sprintf('\r\n\r\n') fcn sprintf(...
                ['\r\n{\r\n' ...
                '    /* provide the lilipace version information */\r\n' ...
                '    const static volatile char lilipace_version_str[] = "' ...
                lilipace_version '";\r\n' ...
                '    *len = ' len_ver ';\r\n' ...
                '    return (lilipace_version_str);\r\n' ...
                '}\r\n'])];
        end
        
        str = [str(1:idx) fcn str(idx+1:end)];
    end % end of function
    
    function str = add_states_copy_fcn(str, mdlName, fileName, ...
        existingFcnNames, fcnName)
        % this function inserts a function in the C-code to copy the value of all
        % states from one address to another containing both the same structure
        
        if nargin < 5
            fcnName = [mdlName '_copy_states'];
        end
        
        % check if the provided file is a header file
        if strcmpi(fileName(end-1:end), '.h')
            bIsHeader = true;
        else
            bIsHeader = false;
        end
        
        % add the follwing function
        fcn = ['void ' fcnName '(RT_MODEL_' mdlName '_T *const' sprintf('\r\n') ...
            '    src, RT_MODEL_' mdlName '_T *const dst)'];
        
        if bIsHeader
            expr = strcat(existingFcnNames, {'(\(|\s+\().*?\);'});  %'LILIPACE_bat_model_terminate\(.*\);'
            [~, idx] = regexp(str, expr);
            idx = max(cell2mat(idx(:)),[],1);
        
            if idx>=length(str(:)) || isempty(idx)
                warning('The function ''%s'' could not be added to the file %s\n', ...
                    fcnName, fileName)
                return
            end
        
            fcn = [sprintf('\r\n') 'extern ' fcn ';' sprintf('\r\n')];
        else
            expr = strcat(existingFcnNames, {'\(.*}'});
            [~, idx] = regexp(str, expr);
            idx = max(cell2mat(idx(:)),[],1);
        
            if idx>=length(str(:)) || isempty(idx)
                warning('The function ''%s'' could not be added to the file %s\n', ...
                    fcnName, fileName)
                return
            end
        
            fcn = [sprintf('\r\n\r\n') fcn sprintf(...
                ['\r\n{\r\n' ...
                '    /* copy state values all contained in dwork from source src to destination dst */\r\n' ...
                '    *(dst->dwork) = *(src->dwork);\r\n' ...
                '}\r\n'])];
        end
        
        str = [str(1:idx) fcn str(idx+1:end)];
    end % end of function
    
    
    function str = get_file_text(fileName)
        % read file
        f = fopen(fileName,'r');
        str = fscanf(f,'%c');
        fclose(f);
    end % end of function
    
    
    function text_to_file(fileName, str)
        fid = fopen(fileName, 'w');
        fprintf(fid, '%s\n', str);
        fclose(fid);
    end % end of function
    
    memcopyFcn = [model '_copy_states'];
    versionFcn = [model '_version'];
    
    functionNames = {
        memcopyFcn;
        versionFcn;
        model;
        };
    
    
    % the functions declarations and definitions need to me modified in all
    % listed files
    files = {
        fullfile(codeFolder, [model '.h']);
        fullfile(codeFolder, [model '.c']);
        };
    
    % get the text of all relevant files
    text = cellfun(@get_file_text, files, 'UniformOutput', false);
    
    % add a function to copy the values of all states from the source address
    % to the target address
    text = cellfun(@(x,y) add_states_copy_fcn(x, model, y, ...
        functionNames, memcopyFcn), ...
        text, files, 'UniformOutput', false);
    
    text = cellfun(@(x,y) add_version_info_fcn(x, model, y, ...
        functionNames, versionFcn), ...
        text, files, 'UniformOutput', false);
    
    % write to the files again
    cellfun(@(x,y) text_to_file(x, y), files, text);
    
    % inform the user about the modifications
    fprintf(['Sucessfully added the ' ...
        'function ''%s'' to the following files:\n'], memcopyFcn)
    fprintf('%s\n', files{:})
    
    % move all relevant .c and .h files that are not contained in the folder
    % already
    move_files(fullfile(codeFolder, 'slprj', 'ert'), ...
        fullfile(codeFolder, [model '_ert_rtw']))
end % end of function