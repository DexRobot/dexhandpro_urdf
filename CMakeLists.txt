cmake_minimum_required(VERSION 3.10)

project(021pro_Ass_urdf)

find_package(catkin REQUIRED)

catkin_package()

foreach(dir config launch meshes urdf mujoco docs tools params scripts isaac)
	install(DIRECTORY ${dir}/
		DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}/${dir})
endforeach(dir)
