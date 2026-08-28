%% Load project
project        = '02_components/01_FDM/02_vehicle/02_forces_moments/03_flap_internal_aero/Flap_internal_aero.prj';
model_name = 'flap_internal_aero';
disp("Loading Simulink Project");
proj = simulinkproject(project);

%% Update buses
disp("Change Buses to Exported");
changeBusesToExported(model_name);

%% Build model wrapper
model = strcat('wrapper_', model_name);
build_model(model)

%% Build scenario generator
model = strcat(model_name, '_scenario_generator');
build_model(model)

%% Close models
bdclose('all');
close(proj);

function build_model(model)
% This function is used to generate C code for the given Simulink model
% It creates a model.zip file 
    %% Load and set the model
    disp("Loading model "+model);
    open_system(model, 'loadonly');

    %% Save original Configuration Set
    original_cs = getActiveConfigSet(model);

    %% Update hardware-specific parameters for parent model
    updateHardwareSettings(model);

    %% Change workspace ports to outports
    disp("Change Workspace to Outports")
    replaceToWorkspaceWithOutports(model);

    %% Do the same for all referenced models
    referencedModels = find_system(model, 'FollowLinks', 'on', 'LookUnderMasks', 'all', 'BlockType', 'ModelReference');
    for i = 1:length(referencedModels)
        refModelBlock = referencedModels{i};
        refModelName = get_param(refModelBlock, 'ModelName');
        disp("Considering referenced model " + refModelName);
        load_system(refModelName);

        %% Change workspace ports to outports
        disp("Change Workspace to Outports")
        replaceToWorkspaceWithOutports(refModelName);

        % Update hardware-specific parameters for referenced model
        updateHardwareSettings(refModelName);
    end

    %% Generate the Code
    disp("Generating Code");
    slbuild(model, 'GenerateCodeOnly', true);

    %% Clean up
    disp("Closing model");
    bdclose(model);
    disp("Cleaning up");
    rtwdemoclean;
end

function updateHardwareSettings(modelName)
    % Function to update hardware-specific settings
    cs = getActiveConfigSet(modelName);

    % Check if the configuration set is a reference and get the referenced configuration set
    if isa(cs, 'Simulink.ConfigSetRef')
        cs = getRefConfigSet(cs);
    end

    switchTarget(cs,'ert_shrlib.tlc',[]);
    set_param(cs,"SupportContinuousTime","on");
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

function changeBusesToExported(modelName)
    % Function to change the DataScope property of all the buses in the model to 'Exported'.
    % Set the dictionary
    myDictionaryObj = Simulink.data.dictionary.open ( [modelName '_dict.sldd'] );
    dDataSectObj = getSection (myDictionaryObj, 'Design Data' );
    
    % Getting all the entries which are buses.
    foundEntries = find (dDataSectObj, '-value' , '-class' , 'Simulink.Bus' );
    
    % For loop for all the found entries (buses), to change the DataScope
    % property.
    for i = 1:length(foundEntries)
        Bus = getValue(foundEntries(i));
        Bus.DataScope = 'Exported';
        setValue(foundEntries(i), Bus)
    end
    
    % Finally, save all dictionaries.
    saveChanges(myDictionaryObj);
end

function replaceToWorkspaceWithOutports(modelName)
    % Find all "To Workspace" blocks
    toWorkspaceBlocks = find_system(modelName, 'BlockType', 'ToWorkspace');

    % Replace each "To Workspace" block with an Outport block
    for i = 1:length(toWorkspaceBlocks)
        blockHandle = get_param(toWorkspaceBlocks{i}, 'Handle');
        position = get_param(blockHandle, 'Position');
        variableName = get_param(blockHandle, 'VariableName');
        sanitizedVariableName = matlab.lang.makeValidName(variableName);

        % Delete "To Workspace" block
        delete_block(blockHandle);

        % Add Outport block
        outportBlockPath = [modelName, '/', sanitizedVariableName];
        add_block('simulink/Sinks/Out1', outportBlockPath, ...
            'Position', position);

        % Set bus name
        busObjectName = [sanitizedVariableName '_bus'];

        % Set the data type of the Outport block to the specified bus object
        set_param(outportBlockPath, 'OutDataTypeStr', ['Bus:' busObjectName]);
    end
end